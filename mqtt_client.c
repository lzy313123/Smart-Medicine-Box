#include <string.h>
#include "esp_log.h"
#include "esp_mqtt.h"
#include "mqtt_client.h"

static const char *TAG = "mqtt_client";

/* ========== 静态变量 ========== */
static esp_mqtt_client_handle_t s_mqtt_client = NULL;
static tts_message_callback_t s_tts_callback = NULL;
static display_data_callback_t s_display_callback = NULL;
static mqtt_connection_callback_t s_conn_callback = NULL;
static bool s_connected = false;

/* ========== 内部函数声明 ========== */
static void mqtt_event_handler(void *handler_args, esp_event_base_t base,
                               int32_t event_id, void *event_data);

/* ========== 公共接口实现 ========== */

esp_err_t mqtt_app_start(tts_message_callback_t tts_cb,
                         display_data_callback_t display_cb,
                         mqtt_connection_callback_t conn_cb)
{
    if (s_mqtt_client != NULL) {
        ESP_LOGW(TAG, "MQTT client already started");
        return ESP_ERR_INVALID_STATE;
    }

    s_tts_callback = tts_cb;
    s_display_callback = display_cb;
    s_conn_callback = conn_cb;

    esp_mqtt_client_config_t mqtt_cfg = {
        .broker.address.uri = MQTT_BROKER_URI,
        .credentials = {
            .client_id = MQTT_CLIENT_ID,
            .username = MQTT_USERNAME,
            .authentication.password = MQTT_PASSWORD,
        },
        .session = {
            .keepalive = 60,
            .disable_clean_session = false,
        },
        .network = {
            .reconnect_timeout_ms = 5000,
            .timeout_ms = 10000,
        },
    };

    s_mqtt_client = esp_mqtt_client_init(&mqtt_cfg);
    if (s_mqtt_client == NULL) {
        ESP_LOGE(TAG, "Failed to initialize MQTT client");
        return ESP_FAIL;
    }

    esp_err_t ret = esp_mqtt_client_register_event(s_mqtt_client,
                                                    ESP_EVENT_ANY_ID,
                                                    mqtt_event_handler,
                                                    NULL);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to register MQTT event handler: %s", esp_err_to_name(ret));
        esp_mqtt_client_destroy(s_mqtt_client);
        s_mqtt_client = NULL;
        return ret;
    }

    ret = esp_mqtt_client_start(s_mqtt_client);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Failed to start MQTT client: %s", esp_err_to_name(ret));
        esp_mqtt_client_destroy(s_mqtt_client);
        s_mqtt_client = NULL;
        return ret;
    }

    ESP_LOGI(TAG, "MQTT client started, connecting to %s...", MQTT_BROKER_URI);
    return ESP_OK;
}

esp_err_t mqtt_app_stop(void)
{
    if (s_mqtt_client == NULL) {
        return ESP_ERR_INVALID_STATE;
    }

    esp_err_t ret = esp_mqtt_client_stop(s_mqtt_client);
    if (ret != ESP_OK) {
        ESP_LOGW(TAG, "Failed to stop MQTT client: %s", esp_err_to_name(ret));
    }

    ret = esp_mqtt_client_destroy(s_mqtt_client);
    if (ret != ESP_OK) {
        ESP_LOGW(TAG, "Failed to destroy MQTT client: %s", esp_err_to_name(ret));
    }

    s_mqtt_client = NULL;
    s_connected = false;
    ESP_LOGI(TAG, "MQTT client stopped");
    return ESP_OK;
}

esp_err_t mqtt_publish_ocr_text(const char *text, int len)
{
    if (!s_connected || s_mqtt_client == NULL) {
        ESP_LOGW(TAG, "Cannot publish OCR text: MQTT not connected");
        return ESP_ERR_INVALID_STATE;
    }

    if (text == NULL || len <= 0) {
        ESP_LOGW(TAG, "Invalid OCR text parameters");
        return ESP_ERR_INVALID_ARG;
    }

    int msg_id = esp_mqtt_client_publish(s_mqtt_client,
                                          TOPIC_OCR_UP,
                                          text,
                                          len,
                                          MQTT_QOS_1,
                                          0);
    if (msg_id < 0) {
        ESP_LOGE(TAG, "Failed to publish OCR text, msg_id=%d", msg_id);
        return ESP_FAIL;
    }

    ESP_LOGI(TAG, "OCR text published (msg_id=%d, len=%d)", msg_id, len);
    return ESP_OK;
}

esp_err_t mqtt_publish_health_data(const char *json_payload, int len)
{
    if (!s_connected || s_mqtt_client == NULL) {
        ESP_LOGW(TAG, "Cannot publish health data: MQTT not connected");
        return ESP_ERR_INVALID_STATE;
    }

    if (json_payload == NULL || len <= 0) {
        ESP_LOGW(TAG, "Invalid health data parameters");
        return ESP_ERR_INVALID_ARG;
    }

    int msg_id = esp_mqtt_client_publish(s_mqtt_client,
                                          TOPIC_DATA_UP,
                                          json_payload,
                                          len,
                                          MQTT_QOS_1,
                                          0);
    if (msg_id < 0) {
        ESP_LOGE(TAG, "Failed to publish health data, msg_id=%d", msg_id);
        return ESP_FAIL;
    }

    ESP_LOGI(TAG, "Health data published (msg_id=%d, len=%d)", msg_id, len);
    return ESP_OK;
}

bool mqtt_is_connected(void)
{
    return s_connected;
}

/* ========== 事件处理 ========== */

static void mqtt_event_handler(void *handler_args, esp_event_base_t base,
                               int32_t event_id, void *event_data)
{
    esp_mqtt_event_handle_t event = (esp_mqtt_event_handle_t)event_data;

    switch ((esp_mqtt_event_id_t)event_id) {

    case MQTT_EVENT_CONNECTED:
        ESP_LOGI(TAG, "MQTT_EVENT_CONNECTED");
        s_connected = true;

        // 订阅 TTS 语音下行主题
        esp_mqtt_client_subscribe(s_mqtt_client, TOPIC_TTS_DOWN, MQTT_QOS_1);
        ESP_LOGI(TAG, "Subscribed to: %s", TOPIC_TTS_DOWN);

        // 订阅药品显示信息下行主题
        esp_mqtt_client_subscribe(s_mqtt_client, TOPIC_DISPLAY_DOWN, MQTT_QOS_1);
        ESP_LOGI(TAG, "Subscribed to: %s", TOPIC_DISPLAY_DOWN);

        // 通知上层连接成功
        if (s_conn_callback != NULL) {
            s_conn_callback(true);
        }
        break;

    case MQTT_EVENT_DISCONNECTED:
        ESP_LOGW(TAG, "MQTT_EVENT_DISCONNECTED");
        s_connected = false;

        // 通知上层连接断开
        if (s_conn_callback != NULL) {
            s_conn_callback(false);
        }
        break;

    case MQTT_EVENT_SUBSCRIBED:
        ESP_LOGI(TAG, "MQTT_EVENT_SUBSCRIBED, msg_id=%d", event->msg_id);
        break;

    case MQTT_EVENT_UNSUBSCRIBED:
        ESP_LOGI(TAG, "MQTT_EVENT_UNSUBSCRIBED, msg_id=%d", event->msg_id);
        break;

    case MQTT_EVENT_PUBLISHED:
        ESP_LOGD(TAG, "MQTT_EVENT_PUBLISHED, msg_id=%d", event->msg_id);
        break;

    case MQTT_EVENT_DATA:
        ESP_LOGI(TAG, "MQTT_EVENT_DATA: topic=%.*s, data_len=%d",
                 event->topic_len, event->topic, event->data_len);

        // ── TTS 语音播报下行 ──
        if (strncmp(event->topic, TOPIC_TTS_DOWN, event->topic_len) == 0) {
            if (s_tts_callback != NULL && event->data_len > 0) {
                s_tts_callback(event->data, event->data_len);
            }
        }
        // ── 药品显示信息下行（JSON 格式，含 name/dosage/contraindications 等）──
        else if (strncmp(event->topic, TOPIC_DISPLAY_DOWN, event->topic_len) == 0) {
            if (s_display_callback != NULL && event->data_len > 0) {
                s_display_callback(event->data, event->data_len);
            }
        }
        break;

    case MQTT_EVENT_ERROR:
        ESP_LOGE(TAG, "MQTT_EVENT_ERROR");
        if (event->error_handle) {
            ESP_LOGE(TAG, "  error_type=%d", event->error_handle->error_type);
        }
        break;

    case MQTT_EVENT_BEFORE_CONNECT:
        ESP_LOGD(TAG, "MQTT_EVENT_BEFORE_CONNECT");
        break;

    default:
        ESP_LOGD(TAG, "Unhandled MQTT event: %" PRIi32, event_id);
        break;
    }
}
