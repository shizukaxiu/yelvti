/*
  叶绿体 - ESP32-P4 智能花盆主控固件配置文件 v3.0
  ============================================================
  新硬件架构（以 ESP32-P4 为主控）：
    - 多盆扩展：每盆独立土壤湿度 + 可选独立水泵
    - 环境传感器：AHT20 温湿度、BH1750 光照（可扩展多路）
    - 水位监测：浮球开关
    - 本地显示：OLED 128x64（I2C）
    - 执行机构：微型水泵、舵机可调遮光挡板、LED 补光灯
    - 视觉：OV2640 摄像头（规划中）
    - 供电：3000mAh 锂电池 + Type-C 充电

  上传前务必修改：
    1. WiFi 名称和密码
    2. 后端服务器地址
    3. 土壤湿度校准值
    4. 各传感器/执行器 GPIO

  依赖库：
    - ArduinoJson by Benoit Blanchon
    - WiFi / HTTPClient / Wire（ESP32 核心内置）
    - Adafruit SSD1306 + Adafruit GFX（OLED，可选）
    - ESP32Servo（舵机，可选）
*/

#ifndef CONFIG_P4_H
#define CONFIG_P4_H

// ========== 1. WiFi 配置 ==========
#define WIFI_SSID       "YOUR_WIFI_SSID"
#define WIFI_PASSWORD   "YOUR_WIFI_PASSWORD"

// ========== 2. 后端服务器地址 ==========
#define SERVER_URL      "http://192.168.137.1:5000/api/data"
#define SERVER_CAPTURE_URL "http://192.168.137.1:5000/api/capture"

// ========== 3. 设备标识 ==========
#define DEVICE_ID       "esp32_p4_001"

// ========== 4. 多盆配置 ==========
#define MAX_POTS        4

// 每盆土壤湿度 ADC 引脚
#define PIN_SOIL_1      1
#define PIN_SOIL_2      2
#define PIN_SOIL_3      3
#define PIN_SOIL_4      4

// 每盆水泵继电器引脚（高电平触发）
#define PIN_PUMP_1      5
#define PIN_PUMP_2      6
#define PIN_PUMP_3      7
#define PIN_PUMP_4      8

// ========== 5. 环境传感器接口 ==========
// AHT20 温湿度（I2C0）
#define PIN_I2C0_SDA    10
#define PIN_I2C0_SCL    11

// BH1750 光照（I2C0，与 AHT20 同总线，地址不同）
// 多路 BH1750 可通过 ADDR 引脚切换地址，或使用 I2C 扩展板
#define ADDR_AHT20      0x38
#define ADDR_BH1750     0x23
#define ADDR_BH1750_ALT 0x5C

// 水位浮球开关（低水位 = LOW）
#define PIN_WATER_LEVEL 12

// 电池电压 ADC（通过分压电阻）
#define PIN_BATTERY     13

// ========== 6. 执行机构 ==========
// 舵机（遮光挡板）
#define PIN_SERVO       14

// LED 补光灯（PWM）
#define PIN_LED_LIGHT   15
#define LED_LIGHT_PWM_CH    3
#define LED_LIGHT_PWM_FREQ  5000
#define LED_LIGHT_PWM_RES   8

// HW-479 RGB 状态 LED（保留，用于本地状态指示）
#define PIN_LED_R       16
#define PIN_LED_G       17
#define PIN_LED_B       18
#define LED_PWM_CH_R    0
#define LED_PWM_CH_G    1
#define LED_PWM_CH_B    2
#define LED_PWM_FREQ    5000
#define LED_PWM_RES     8

// OLED 显示（I2C0）
#define OLED_WIDTH      128
#define OLED_HEIGHT     64
#define OLED_ADDR       0x3C

// ========== 7. 摄像头（OV2640，规划中）==========
// ESP32-P4 摄像头接口与 ESP32-CAM 不同，以下为占位引脚
// #define CAM_PWDN     -1
// #define CAM_RESET    -1
// #define CAM_XCLK     -1
// #define CAM_SIOD     PIN_I2C0_SDA
// #define CAM_SIOC     PIN_I2C0_SCL
// #define CAM_D0       -1
// #define CAM_D1       -1
// #define CAM_D2       -1
// #define CAM_D3       -1
// #define CAM_D4       -1
// #define CAM_D5       -1
// #define CAM_D6       -1
// #define CAM_D7       -1
// #define CAM_VSYNC    -1
// #define CAM_HREF     -1
// #define CAM_PCLK     -1

// ========== 8. 运行模式 ==========
#define DEFAULT_RUN_MODE     "continuous"
#define SLEEP_INTERVAL_US    7200000000ULL
#define UPLOAD_INTERVAL_MS   10000
#define WIFI_TIMEOUT_MS      15000

// ========== 9. 安全与校准 ==========
#define PUMP_MAX_SECONDS     60
#define FILTER_WINDOW        5
#define HISTORY_LEN          24

// 土壤湿度校准：ADC 值
#define SOIL_AIR_VALUE       2598
#define SOIL_WATER_VALUE     980

// 电池电压分压系数：V_bat = ADC * BAT_VOLT_FACTOR
#define BAT_VOLT_FACTOR      0.004

// 软校准
#define TEMP_CAL_OFFSET      0.0
#define HUM_CAL_OFFSET       0.0
#define HUM_CAL_FACTOR       1.0
#define LIGHT_CAL_FACTOR     1.0

#endif // CONFIG_P4_H
