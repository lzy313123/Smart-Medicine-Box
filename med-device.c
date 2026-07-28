/**
 * @file med-device.c
 * @brief 智能药品识别与用药安全系统 - ESP32-P4 固件主入口
 *
 * 功能流程：
 *   1. 初始化 NVS（非易失性存储）
 *   2. WiFi SmartConfig 配网 + 连接
 *   3. 初始化摄像头
 *   4. 连接 MQTT Broker
 *   5. 主循环：拍照 → JPEG 上传 → 云识别
 */

#include <stdio.h>
#include <string.h>
#include <stdlib.h>
#include "freertos/FreeRTOS.h"
#include "freertos/task.h"
#include "freertos/queue.h"
#include "freertos/event_groups.h"
#include "esp_system.h"
#include "esp_log.h"
#include "esp_event.h"
#include "nvs_flash.h"
#include "cJSON.h"

#include "wifi_smartconfig.h"
#include "camera_handler.h"
#include "mqtt_client.h"

static const char *TAG = "med-device";

/* ========== 事件组定义 ========== */
#define EVENT_WIFI_CONNECTED    BIT0
#define EVENT_MQTT_CONNECTED    BIT1
#define EVENT_DISPLAY_UPDATED   BIT2  /* 有新药品显示数据 */

static EventGroupHandle_t event_group;

/* ========== 任务句柄 ========== */
static TaskHandle_t main_task_handle = NULL;

/* ========== 药品显示数据结构 ========== */

/**
 * 存储云端下发的药品识别结果，
 * UI 界面可以直接读取此结构体更新屏幕
 */
typedef struct {
    char name[64];
    char specification[128];
    char dosage[512];
    char contraindications[512];
    char indication[512];
    char adverse_reactions[512];
    char ingredients[256];
    char manufacturer[128];
    char similar_medicine[256];
    bool valid;  /* true 表示数据有效，可供显示 */
} medicine_display_t;

static medicine_display_t s_med_display = { .valid = false };

/**
 * @brief 获取当前药品显示数据
 *        供 UI 界面调用，读取最新识别结果
 */
const medicine_display_t* med_get_display_data(void)
{
    return &s_med_display;
}

/**
 * @brief 清除当前显示数据
 *        拍照前调用，让屏幕回到"识别中..."状态
 */
void med_clear_display_data(void)
{
    s_med_display.valid = false;
    s_med_display.name[0] = '\0';
}

/* ========== 回调函数实现 ========== */

/**
 * @brief MQTT 连接状态回调
 */
static void on_mqtt_connection(bool connected)
{
    if (connected) {
        ESP_LOGI(TAG, "MQTT connected to broker");
        xEventGroupSetBits(event_group, EVENT_MQTT_CONNECTED);
    } else {
        ESP_LOGW(TAG, "MQTT disconnected from broker");
        xEventGroupClearBits(event_group, EVENT_MQTT_CONNECTED);
    }
}

/**
 * @brief TTS 消息回调（当前未启用音频播报）
 */
static void on_tts_message(const char *data, int len)
{
    ESP_LOGI(TAG, "TTS received: %.*s", len, data);
}

/**
 * @brief 药品显示信息回调 - 解析云端下发的 JSON 并更新屏幕数据
 *
 * 云端下发的 JSON 格式：
 * {
 *   "deviceId": "med-device-001",
 *   "msgType": "display_medicine_info",
 *   "data": {
 *     "name": "阿莫西林胶囊",
 *     "specification": "0.5g*24粒",
 *     "dosage": "口服...",
 *     "contraindications": "对青霉素过敏者禁用...",
 *     "indication": "适用于敏感菌引起的感染...",
 *     "adverse_reactions": "恶心、呕吐...",
 *     "ingredients": "阿莫西林",
 *     "manufacturer": "珠海联邦制药",
 *     "similarMedicine": "头孢氨苄胶囊,阿奇霉素片"
 *   }
 * }
 */
static void on_display_data(const char *json_data, int len)
{
    ESP_LOGI(TAG, "Display data received (%d bytes)", len);

    /* 解析 JSON */
    cJSON *root = cJSON_ParseWithLength(json_data, len);
    if (root == NULL) {
        ESP_LOGE(TAG, "JSON parse failed");
        return;
    }

    cJSON *data = cJSON_GetObjectItem(root, "data");
    if (data == NULL) {
        ESP_LOGE(TAG, "JSON missing 'data' field");
        cJSON_Delete(root);
        return;
    }

    /* 逐字段读取 */
    medicine_display_t md = { .valid = false };

    #define GET_STR(field, dest) do { \
        cJSON *item = cJSON_GetObjectItem(field, #dest); \
        if (cJSON_IsString(item)) { \
            strncpy(md.dest, item->valuestring, sizeof(md.dest) - 1); \
            md.dest[sizeof(md.dest) - 1] = '\0'; \
        } \
    } while(0)

    GET_STR(data, name);
    GET_STR(data, specification);
    GET_STR(data, dosage);
    GET_STR(data, contraindications);
    GET_STR(data, indication);
    GET_STR(data, adverse_reactions);
    GET_STR(data, ingredients);
    GET_STR(data, manufacturer);
    GET_STR(data, similarMedicine);  /* 注意 JSON 中是 similarMedicine */

    #undef GET_STR

    md.valid = (md.name[0] != '\0');

    /* 更新全局数据（临界区保护） */
    taskENTER_CRITICAL();
    memcpy(&s_med_display, &md, sizeof(medicine_display_t));
    taskEXIT_CRITICAL();

    /* 通知主任务/UI 有新数据 */
    xEventGroupSetBits(event_group, EVENT_DISPLAY_UPDATED);

    ESP_LOGI(TAG, "药品显示已更新: %s", md.name);
    if (md.valid) {
        ESP_LOGI(TAG, "  规格: %s", md.specification);
        ESP_LOGI(TAG, "  用法: %s", md.dosage);
        ESP_LOGI(TAG, "  禁忌: %s", md.contraindications);
    }

    cJSON_Delete(root);
}

/* ========== 核心功能函数 ========== */

/**
 * @brief 拍照并上传 OCR 识别请求
 *
 * 流程：
 *   1. 清除旧的显示数据
 *   2. 调用摄像头拍照
 *   3. 将 JPEG 图片通过 MQTT 发布到 OCR 上行主题
 *   4. 释放帧缓冲
 */
static esp_err_t capture_and_upload(void)
{
    uint8_t *img_buf = NULL;
    size_t img_len = 0;

    /* 清除旧显示数据，屏幕显示"识别中..." */
    med_clear_display_data();

    ESP_LOGI(TAG, "Capturing photo...");

    /* 拍照 */
    esp_err_t ret = camera_capture(&img_buf, &img_len);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Camera capture failed: %s", esp_err_to_name(ret));
        return ret;
    }

    ESP_LOGI(TAG, "Photo captured: %d bytes", img_len);

    /* 检查 MQTT 连接状态 */
    if (!mqtt_is_connected()) {
        ESP_LOGE(TAG, "MQTT not connected, cannot upload");
        camera_release_fb();
        return ESP_ERR_INVALID_STATE;
    }

    /* 发布图片到 OCR 上行主题 */
    ret = mqtt_publish_ocr_text((const char *)img_buf, img_len);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "OCR upload failed: %s", esp_err_to_name(ret));
    } else {
        ESP_LOGI(TAG, "OCR image uploaded successfully, waiting for cloud response...");
    }

    /* 释放帧缓冲 */
    camera_release_fb();

    return ret;
}

/**
 * @brief 等待云端回传结果显示
 * @param timeout_ms  最大等待毫秒
 * @return true 收到有效显示数据, false 超时
 */
static bool wait_for_display(uint32_t timeout_ms)
{
    EventBits_t bits = xEventGroupWaitBits(
        event_group,
        EVENT_DISPLAY_UPDATED,
        pdTRUE,          /* 自动清除标志 */
        pdFALSE,         /* 任意一个满足即可 */
        pdMS_TO_TICKS(timeout_ms)
    );
    return (bits & EVENT_DISPLAY_UPDATED) != 0;
}

/* ========== 主任务 ========== */

/**
 * @brief 主任务函数
 *
 * 负责系统初始化 + 状态等待
 * 拍照触发由 UI 界面按钮控制（通过 capture_and_upload() 暴露）
 */
static void main_task(void *pvParameters)
{
    ESP_LOGI(TAG, "Main task started");

    /* 等待 WiFi 连接 */
    ESP_LOGI(TAG, "Waiting for WiFi connection...");
    EventBits_t bits = xEventGroupWaitBits(
        event_group,
        EVENT_WIFI_CONNECTED,
        pdFALSE,
        pdTRUE,
        pdMS_TO_TICKS(60000)  /* 60 秒超时 */
    );

    if (!(bits & EVENT_WIFI_CONNECTED)) {
        ESP_LOGE(TAG, "WiFi connection timeout, restarting...");
        vTaskDelay(pdMS_TO_TICKS(3000));
        esp_restart();
    }

    ESP_LOGI(TAG, "WiFi connected!");

    /* 等待 MQTT 连接 */
    ESP_LOGI(TAG, "Waiting for MQTT connection...");
    bits = xEventGroupWaitBits(
        event_group,
        EVENT_MQTT_CONNECTED,
        pdFALSE,
        pdTRUE,
        pdMS_TO_TICKS(30000)  /* 30 秒超时 */
    );

    if (!(bits & EVENT_MQTT_CONNECTED)) {
        ESP_LOGE(TAG, "MQTT connection timeout, restarting...");
        vTaskDelay(pdMS_TO_TICKS(3000));
        esp_restart();
    }

    ESP_LOGI(TAG, "MQTT connected! System ready.");

    /* 初始化完成后进入低功耗等待模式
     * 拍照由 UI 界面按钮触发: capture_and_upload() → wait_for_display()
     */
    ESP_LOGI(TAG, "System initialized. Waiting for UI trigger...");

    while (1) {
        /* 系统后台任务：监控连接状态 */
        if (!wifi_is_connected()) {
            ESP_LOGW(TAG, "WiFi disconnected, waiting...");
            xEventGroupWaitBits(event_group, EVENT_WIFI_CONNECTED,
                                pdFALSE, pdTRUE, portMAX_DELAY);
        }
        if (!mqtt_is_connected()) {
            ESP_LOGW(TAG, "MQTT disconnected, waiting...");
            xEventGroupWaitBits(event_group, EVENT_MQTT_CONNECTED,
                                pdFALSE, pdTRUE, portMAX_DELAY);
        }
        vTaskDelay(pdMS_TO_TICKS(5000));
    }
}

/* ========== 应用入口 ========== */

void app_main(void)
{
    ESP_LOGI(TAG, "========================================");
    ESP_LOGI(TAG, "  Smart Medicine Box - ESP32-P4 Firmware");
    ESP_LOGI(TAG, "  Device ID: med-device-001");
    ESP_LOGI(TAG, "  Version: 1.0.0");
    ESP_LOGI(TAG, "========================================");

    /* 1. 初始化 NVS */
    esp_err_t ret = nvs_flash_init();
    if (ret == ESP_ERR_NVS_NO_FREE_PAGES || ret == ESP_ERR_NVS_NEW_VERSION_FOUND) {
        ESP_LOGW(TAG, "NVS partition truncated, erasing...");
        ESP_ERROR_CHECK(nvs_flash_erase());
        ret = nvs_flash_init();
    }
    ESP_ERROR_CHECK(ret);
    ESP_LOGI(TAG, "NVS initialized");

    /* 2. 创建事件组 */
    event_group = xEventGroupCreate();
    if (event_group == NULL) {
        ESP_LOGE(TAG, "Failed to create event group");
        return;
    }

    /* 3. 初始化 WiFi SmartConfig */
    ESP_LOGI(TAG, "Initializing WiFi SmartConfig...");
    ret = wifi_smartconfig_init();
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "WiFi SmartConfig init failed: %s", esp_err_to_name(ret));
        return;
    }

    /* 等待 WiFi 连接 */
    ret = wifi_wait_connected(120000);  /* 最多等待 2 分钟 */
    if (ret == ESP_OK) {
        xEventGroupSetBits(event_group, EVENT_WIFI_CONNECTED);
        ESP_LOGI(TAG, "WiFi connected successfully");
    } else {
        ESP_LOGW(TAG, "WiFi connection timeout, will retry in main task");
    }

    /* 4. 初始化摄像头 */
    ESP_LOGI(TAG, "Initializing camera...");
    ret = camera_init();
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "Camera init failed: %s", esp_err_to_name(ret));
    } else {
        ESP_LOGI(TAG, "Camera initialized");
    }

    /* 5. 启动 MQTT 客户端（挂载 TTS + 显示 + 连接状态回调） */
    ESP_LOGI(TAG, "Starting MQTT client...");
    ret = mqtt_app_start(on_tts_message, on_display_data, on_mqtt_connection);
    if (ret != ESP_OK) {
        ESP_LOGE(TAG, "MQTT client start failed: %s", esp_err_to_name(ret));
        return;
    }

    /* 6. 创建主任务 */
    BaseType_t task_ret = xTaskCreate(
        main_task,
        "main_task",
        8192,       /* 栈大小 8KB */
        NULL,
        5,          /* 优先级 */
        &main_task_handle
    );

    if (task_ret != pdPASS) {
        ESP_LOGE(TAG, "Failed to create main task");
        return;
    }

    ESP_LOGI(TAG, "System initialization complete!");
}
