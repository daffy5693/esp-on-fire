/* SPDX-License-Identifier: MIT
 *
 * ESP on Fire: turns an ESP32-C6 into the Wi-Fi receiver for the Amazon
 * Fire TV Game Controller (2nd gen). It provides the network and passes Ozmo
 * packets (Ethertype 0x892E) over USB to esp_on_fire.py.
 *
 * Frames on the USB link, both directions:
 *   A5 5A | type | length (2, LE) | payload | Fletcher-16 of type..payload (2)
 * PC -> ESP: 'C' start network: antenna, channel, BSSID(6), n, SSID, m, passphrase
 *            'W' open push button pairing (WPS)
 *            'T' transmit Ethernet frame, 'P' ping, 'S' stop network
 *            'V' ask for the firmware version
 * ESP -> PC: 'R' received Ethernet frame, 'L' message (text),
 *            'P' status: name, interface version and on/off, 'V' firmware version
 * If the PC stays silent for 15 s, the network is switched off.
 */
#include <stdarg.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include "driver/gpio.h"
#include "driver/usb_serial_jtag.h"
#include "esp_app_desc.h"
#include "esp_event.h"
#include "esp_mac.h"
#include "esp_private/wifi.h"
#include "esp_wifi.h"
#include "esp_wps.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "nvs_flash.h"

#define INTERFACE "esp_on_fire 2"
#define MAX_PAYLOAD 1600
/* Pins of the Seeed Studio XIAO ESP32-C6, adapt them for other boards */
#define LED GPIO_NUM_15            /* on when LOW */
#define RF_POWER GPIO_NUM_3        /* LOW = antenna switch powered */
#define RF_SELECT GPIO_NUM_14      /* HIGH = external antenna */

static SemaphoreHandle_t send_lock;
static bool running;               /* only used by usb_task */
static volatile bool pairing_over; /* set by on_event, handled by usb_task */

static uint16_t checksum(uint16_t start, const uint8_t *d, size_t n)
{
    uint32_t a = start & 0xFF, b = start >> 8;
    while (n--) {
        a = (a + *d++) % 255;
        b = (b + a) % 255;
    }
    return b << 8 | a;
}

static void send_frame(char type, const void *payload, size_t n)
{
    static uint8_t buffer[MAX_PAYLOAD + 7];
    if (n > MAX_PAYLOAD || !usb_serial_jtag_is_connected()) {
        return;
    }
    xSemaphoreTake(send_lock, portMAX_DELAY);
    buffer[0] = 0xA5;
    buffer[1] = 0x5A;
    buffer[2] = type;
    buffer[3] = n;
    buffer[4] = n >> 8;
    memcpy(buffer + 5, payload, n);
    uint16_t p = checksum(0, buffer + 2, n + 3);
    buffer[5 + n] = p;
    buffer[6 + n] = p >> 8;
    /* The driver takes the whole frame or nothing. Received packets must not hold up
     * the Wi-Fi task: if the PC does not read them, they are dropped. */
    usb_serial_jtag_write_bytes(buffer, n + 7, type == 'R' ? 0 : pdMS_TO_TICKS(20));
    xSemaphoreGive(send_lock);
}

static void send_status(bool on)
{
    const char *text = on ? INTERFACE " on" : INTERFACE " off";
    send_frame('P', text, strlen(text));
}

static void report(const char *format, ...)
{
    char text[160];
    va_list a;
    va_start(a, format);
    int n = vsnprintf(text, sizeof text, format, a);
    va_end(a);
    if (n < 0) {
        return;
    }
    send_frame('L', text, n < (int)sizeof text ? n : (int)sizeof text - 1);
}

static bool check(const char *what, esp_err_t e)
{
    if (e != ESP_OK) {
        report("ERROR %s: %s", what, esp_err_to_name(e));
    }
    return e == ESP_OK;
}

static bool is_ozmo(const uint8_t *d, size_t n)
{
    return n >= 20 && d[12] == 0x89 && d[13] == 0x2E;
}

static esp_err_t on_packet(void *data, uint16_t n, void *eb)
{
    const uint8_t *d = data;
    if (is_ozmo(d, n)) {
        send_frame('R', d, n);
    }
    esp_wifi_internal_free_rx_buffer(eb);
    return ESP_OK;
}

static void on_event(void *arg, esp_event_base_t base, int32_t id, void *data)
{
    switch (id) {
    case WIFI_EVENT_AP_START:
        check("receiver", esp_wifi_internal_reg_rxcb(WIFI_IF_AP, on_packet));
        send_status(true);
        report("Network is up.");
        break;
    case WIFI_EVENT_AP_STACONNECTED: {
        wifi_event_ap_staconnected_t *e = data;
        /* Set again on every connection to be sure the callback is active */
        check("receiver", esp_wifi_internal_reg_rxcb(WIFI_IF_AP, on_packet));
        gpio_set_level(LED, 0);
        report("Device " MACSTR " joined.", MAC2STR(e->mac));
        break;
    }
    case WIFI_EVENT_AP_STADISCONNECTED: {
        wifi_event_ap_stadisconnected_t *e = data;
        gpio_set_level(LED, 1);
        report("Device " MACSTR " left (reason %d).", MAC2STR(e->mac), e->reason);
        break;
    }
    case WIFI_EVENT_AP_WPS_RG_SUCCESS:
        report("Pairing successful.");
        break;
    case WIFI_EVENT_AP_WPS_RG_FAILED:
        report("Pairing failed.");
        break;
    case WIFI_EVENT_AP_WPS_RG_TIMEOUT:
        pairing_over = true;
        report("Pairing timed out.");
        break;
    case WIFI_EVENT_AP_WPS_RG_PBC_OVERLAP:
        pairing_over = true;
        report("Pairing: two devices tried to pair at the same time.");
        break;
    default:
        break;
    }
}

static bool stop_network(void)
{
    if (running) {
        esp_wifi_ap_wps_disable();
        if (!check("stop", esp_wifi_stop())) {
            return false;
        }
        running = false;
    }
    gpio_set_level(LED, 1);
    return true;
}

static void start_network(const uint8_t *d, size_t n)
{
    if (n < 10 || d[8] < 1 || d[8] > 32 || n < 10u + d[8]) {
        report("ERROR: incomplete network data.");
        return;
    }
    const uint8_t *ssid = d + 9;
    size_t sl = d[8], pl = d[9 + sl];
    if (pl < 8 || pl > 63 || n != 10 + sl + pl) {
        report("ERROR: the passphrase needs 8 to 63 characters.");
        return;
    }
    if (d[1] < 1 || d[1] > 11 || (d[2] & 1)) {
        report("ERROR: invalid channel or address.");
        return;
    }
    if (!stop_network()) {
        return;
    }
    gpio_set_level(RF_POWER, 0);
    vTaskDelay(pdMS_TO_TICKS(50));
    gpio_set_level(RF_SELECT, d[0] ? 1 : 0);

    wifi_config_t c = {0};
    memcpy(c.ap.ssid, ssid, sl);
    c.ap.ssid_len = sl;
    memcpy(c.ap.password, ssid + sl + 1, pl);
    c.ap.channel = d[1];
    c.ap.authmode = WIFI_AUTH_WPA2_PSK;
    c.ap.pairwise_cipher = WIFI_CIPHER_TYPE_CCMP;
    c.ap.max_connection = 2;
    c.ap.beacon_interval = 100;
    c.ap.dtim_period = 2;
    if (check("mode", esp_wifi_set_mode(WIFI_MODE_AP)) &&
        check("address", esp_wifi_set_mac(WIFI_IF_AP, d + 2)) &&
        check("config", esp_wifi_set_config(WIFI_IF_AP, &c)) &&
        check("protocol", esp_wifi_set_protocol(WIFI_IF_AP, WIFI_PROTOCOL_11B | WIFI_PROTOCOL_11G)) &&
        check("start", esp_wifi_start())) {
        running = true;
        esp_wifi_set_ps(WIFI_PS_NONE);
        report("%s antenna, channel %d, address " MACSTR, d[0] ? "External" : "Internal", d[1], MAC2STR(d + 2));
    }
}

static void open_pairing(void)
{
    if (!running) {
        report("ERROR: start the network before pairing.");
        return;
    }
    esp_wps_config_t w = WPS_CONFIG_INIT_DEFAULT(WPS_TYPE_PBC);
    esp_wifi_ap_wps_disable();
    pairing_over = false;
    if (check("WPS", esp_wifi_ap_wps_enable(&w)) && check("WPS start", esp_wifi_ap_wps_start(NULL))) {
        report("Pairing is open.");
    }
}

static void handle_frame(char type, uint8_t *d, size_t n)
{
    switch (type) {
    case 'C':
        start_network(d, n);
        break;
    case 'W':
        open_pairing();
        break;
    case 'T':
        if (running && is_ozmo(d, n)) {
            esp_wifi_internal_tx(WIFI_IF_AP, d, n);
        }
        break;
    case 'P':
        send_status(running);
        break;
    case 'V': {
        const char *version = esp_app_get_description()->version;
        send_frame('V', version, strlen(version));
        break;
    }
    case 'S':
        stop_network();
        break;
    default:
        break;
    }
}

static void usb_task(void *arg)
{
    static uint8_t payload[MAX_PAYLOAD];
    uint8_t chunk[256], head[3] = {0}, tail[2] = {0};
    int state = 0;
    TickType_t last_heard = xTaskGetTickCount();
    size_t i = 0, length = 0;
    for (;;) {
        int n = usb_serial_jtag_read_bytes(chunk, sizeof chunk, pdMS_TO_TICKS(1000));
        if (running && xTaskGetTickCount() - last_heard > pdMS_TO_TICKS(15000)) {
            stop_network();
        }
        if (pairing_over) {
            /* ESP-IDF disables WPS after a pairing attempt, but not if nobody tried */
            pairing_over = false;
            esp_wifi_ap_wps_disable();
        }
        for (int k = 0; k < n; k++) {
            uint8_t b = chunk[k];
            switch (state) {
            case 0:
                state = b == 0xA5;
                break;
            case 1:
                state = b == 0x5A ? 2 : b == 0xA5;
                i = 0;
                break;
            case 2:
                head[i++] = b;
                if (i == 3) {
                    length = head[1] | head[2] << 8;
                    i = 0;
                    state = length > MAX_PAYLOAD ? 0 : length ? 3 : 4;
                }
                break;
            case 3:
                payload[i++] = b;
                if (i == length) {
                    i = 0;
                    state = 4;
                }
                break;
            case 4:
                tail[i++] = b;
                if (i == 2) {
                    uint16_t p = checksum(checksum(0, head, 3), payload, length);
                    if (p == (tail[0] | tail[1] << 8)) {
                        last_heard = xTaskGetTickCount();
                        handle_frame(head[0], payload, length);
                    }
                    state = 0;
                }
                break;
            }
        }
    }
}

void app_main(void)
{
    gpio_config_t g = {.pin_bit_mask = 1ULL << LED | 1ULL << RF_POWER | 1ULL << RF_SELECT, .mode = GPIO_MODE_OUTPUT};
    gpio_config(&g);
    gpio_set_level(LED, 1);
    gpio_set_level(RF_POWER, 0);
    send_lock = xSemaphoreCreateMutex();
    if (send_lock == NULL) {
        abort();
    }

    usb_serial_jtag_driver_config_t u = {.tx_buffer_size = 8192, .rx_buffer_size = 8192};
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&u));

    /* Holds radio calibration only. Erase it just for the two errors that need it. */
    esp_err_t e = nvs_flash_init();
    if (e == ESP_ERR_NVS_NO_FREE_PAGES || e == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_ERROR_CHECK(nvs_flash_erase());
        e = nvs_flash_init();
    }
    ESP_ERROR_CHECK(e);
    ESP_ERROR_CHECK(esp_event_loop_create_default());
    wifi_init_config_t w = WIFI_INIT_CONFIG_DEFAULT();
    ESP_ERROR_CHECK(esp_wifi_init(&w));
    ESP_ERROR_CHECK(esp_wifi_set_storage(WIFI_STORAGE_RAM));
    ESP_ERROR_CHECK(esp_event_handler_register(WIFI_EVENT, ESP_EVENT_ANY_ID, on_event, NULL));
    if (xTaskCreate(usb_task, "usb", 6144, NULL, 10, NULL) != pdPASS) {
        abort();
    }
}
