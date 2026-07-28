#ifndef MQTT_CLIENT_H
#define MQTT_CLIENT_H

#include "esp_err.h"
#include "mqtt_client.h"

#ifdef __cplusplus
extern "C" {
#endif

/* ========== MQTT 配置 ========== */
#define MQTT_BROKER_URI         "mqtt://81.71.46.10:1883"
#define MQTT_CLIENT_ID          "med-device-001"
#define MQTT_USERNAME           "esp_server"
#define MQTT_PASSWORD           "MQTT@123456"

/* ========== MQTT 主题定义 ========== */
#define TOPIC_OCR_UP            "med/med-device-001/ocr/up/text"
#define TOPIC_DATA_UP           "med/med-device-001/data/up/health"
#define TOPIC_TTS_DOWN          "med/med-device-001/voice/down/tts"
#define TOPIC_DISPLAY_DOWN      "med/med-device-001/display/down/info"

/* ========== MQTT QoS 级别 ========== */
#define MQTT_QOS_0              0
#define MQTT_QOS_1              1
#define MQTT_QOS_2              2

/* ========== 回调函数类型定义 ========== */

/**
 * @brief TTS 下行消息回调
 * @param data  接收到的音频数据
 * @param len   数据长度
 */
typedef void (*tts_message_callback_t)(const char *data, int len);

/**
 * @brief 药品显示信息下行回调（JSON 格式药品详情）
 * @param json_data  完整的 JSON 字符串（含 name/dosage/contraindications 等）
 * @param len        数据长度
 *
 * JSON 结构示例：
 * {"deviceId":"med-device-001","msgType":"display_medicine_info",
 *  "data":{"name":"阿莫西林胶囊","specification":"0.5g*24粒",
 *          "dosage":"口服...","contraindications":"...","indication":"...",
 *          "adverse_reactions":"...","ingredients":"...","manufacturer":"...",
 *          "similarMedicine":"..."}}
 */
typedef void (*display_data_callback_t)(const char *json_data, int len);

/**
 * @brief MQTT 连接状态回调
 * @param connected  true 已连接, false 已断开
 */
typedef void (*mqtt_connection_callback_t)(bool connected);

/* ========== 公共接口 ========== */

/**
 * @brief 初始化并启动 MQTT 客户端
 * @param tts_cb       TTS 消息回调（可为 NULL）
 * @param display_cb   药品显示信息回调（可为 NULL）
 * @param conn_cb      连接状态回调（可为 NULL）
 * @return ESP_OK 成功, 其他值表示失败
 */
esp_err_t mqtt_app_start(tts_message_callback_t tts_cb,
                         display_data_callback_t display_cb,
                         mqtt_connection_callback_t conn_cb);

/**
 * @brief 停止 MQTT 客户端并释放资源
 * @return ESP_OK 成功, 其他值表示失败
 */
esp_err_t mqtt_app_stop(void);

/**
 * @brief 发布 OCR 识别文本到云端
 * @param text  识别出的药品文本
 * @param len   文本长度
 * @return ESP_OK 成功, 其他值表示失败
 */
esp_err_t mqtt_publish_ocr_text(const char *text, int len);

/**
 * @brief 发布健康数据记录到云端
 * @param json_payload  JSON 格式的健康数据
 * @param len           数据长度
 * @return ESP_OK 成功, 其他值表示失败
 */
esp_err_t mqtt_publish_health_data(const char *json_payload, int len);

/**
 * @brief 检查 MQTT 是否已连接
 * @return true 已连接, false 未连接
 */
bool mqtt_is_connected(void);

#ifdef __cplusplus
}
#endif

#endif /* MQTT_CLIENT_H */
