/*
  植管 - 用户配置文件 v2.4（三传感器模式版）
  ===================
  已验证传感器清单：
    - 土壤湿度：DFRobot SEN0193 电容式（ADC 模拟）
    - 温湿度：AHT20-F（I2C 数字，SDA=GPIO16 SCL=GPIO17，地址 0x38）
    - 光照：BH1750FVI-TR（I2C 数字，SDA=GPIO13 SCL=GPIO14，地址 0x23）
  上传前必须修改：
    1. WiFi 名称和密码
    2. 后端服务器地址（运行 app.py 的电脑 IP）
    3. 土壤湿度校准值（SOIL_AIR_VALUE / SOIL_WATER_VALUE）
*/

#ifndef CONFIG_H        // 包含防护：防止头文件被重复包含
#define CONFIG_H

// ========== 1. WiFi 配置（必须修改）==========
#define WIFI_SSID       "SHIZUKA 4262"
#define WIFI_PASSWORD   ">N8f3817"

// 重要提示：ESP32 只支持 2.4GHz WiFi，不支持 5GHz！

// ========== 2. 后端服务器地址（必须修改）==========
// 在运行 python app.py 的电脑上，cmd 运行 ipconfig，找到 IPv4 地址
#define SERVER_URL      "http://192.168.137.1:5000/api/data"

// ========== 3. 设备标识（可选修改）==========
#define DEVICE_ID       "esp32_001"

// ========== 4. 传感器引脚与接口 ==========
// 土壤湿度（电容式模拟传感器 SEN0193）接 ESP32 ADC
#define PIN_SOIL       5

// I2C 总线（AHT20 温湿度 + BH1750 光照 各用独立总线）
// 因为面包板较小，一个传感器不并联，分别接不同的 GPIO
// ESP32-S3 有两路硬件 I2C，互不影响
// AHT20 温湿度传感器专用 I2C（第一路硬件 I2C）
#define PIN_AHT20_SDA    16
#define PIN_AHT20_SCL    17

// BH1750 光照传感器专用 I2C（第二路硬件 I2C）
#define PIN_BH1750_SDA   13
#define PIN_BH1750_SCL   14

// 旧并联配置（已废弃）：
// #define PIN_I2C_SDA    4
// #define PIN_I2C_SCL    35

// ========== 水泵继电器配置 ==========
// 水泵通过继电器模块控制，继电器信号引脚接 ESP32 GPIO18
// 接线方式：
//   继电器 VCC  -> ESP32 5V 或 3.3V（根据继电器要求）
//   继电器 GND  -> ESP32 GND
//   继电器 IN   -> ESP32 GPIO18
//   继电器输出  -> 5V 小水泵正负极（常开 COM/NO 接水泵）
//
// 控制逻辑：
//   digitalWrite(PIN_PUMP, HIGH)  -> 继电器闭合 -> 水泵开启
//   digitalWrite(PIN_PUMP, LOW)   -> 继电器断开 -> 水泵关闭
//
// 安全保护：
//   1. 水泵运行时间由后端决定（1-60秒），固件自动关闭
//   2. 单次最大运行时间硬限制 60 秒，防止意外持续运行
//   3. Deep Sleep 前确保水泵已关闭
#define PIN_PUMP       18

// 水泵单次最大运行时间（秒），硬保护上限
#define PUMP_MAX_SECONDS  60

// HW-479 共阴极 RGB LED（3路PWM分别控制R/G/B）
#define PIN_LED_R      19
#define PIN_LED_G      20   // 根据实际接线修改
#define PIN_LED_B      21   // 根据实际接线修改

// PWM 通道配置（ESP32 有16个独立PWM通道，0/1/2 分配给LED）
#define LED_PWM_CH_R   0
#define LED_PWM_CH_G   1
#define LED_PWM_CH_B   2
#define LED_PWM_FREQ   5000
#define LED_PWM_RES    8

// ========== 5. 土壤湿度校准（必须根据实际校准后填写！）==========
//
// ⚠️ 重要说明：电容式土壤湿度传感器测的是介电常数。
//    空气的介电常数 ≈ 1，水的介电常数 ≈ 80，差异极大。
//    因此 "空气中的读数" 和 "水中的读数" 就是个天然极值点，
//    不需要实验级别的干燥空气，室内空气即可！
//
// 校准步骤：
// 1. 【干燥】将传感器探头完全暴露在空气中（不接任何物体），
//         静置 1-2 分钟待读数稳定，记录串口输出的 ADC 值 → 填入 SOIL_AIR_VALUE
//    （如需更干的参考：可用吹风机冷风档吹 10 秒，或放入硅胶干燥剂袋中 5 分钟）
//
// 2. 【湿润】将传感器插入清水中（水面不超过红色警戒线，避免电路进水），
//         记录串口输出的 ADC 值 → 填入 SOIL_WATER_VALUE
//
// ⚠️ 电容式传感器输出与湿度成反比：
//    空气中（最干）→ ADC 值最大
//    水中（最湿）   → ADC 值最小
//
// 经验默认值（后续请根据实测精标）
#define SOIL_AIR_VALUE     2598   // 空气中实测 ADC 值（最大）【已精校】
#define SOIL_WATER_VALUE   980    // 水中实测 ADC 值（最小）【已精校】

// ========== 6. I2C 传感器地址 ==========
// 当前实际使用的传感器地址
#define ADDR_AHT20         0x38   // AHT20-F 温湿度（固定地址）
#define ADDR_BH1750        0x23   // BH1750 光照（ADDR引脚接地时的地址）
#define ADDR_BH1750_ALT    0x5C   // BH1750 备用地址（ADDR引脚接VCC时）

// 以下地址为预留，当前因硬件未使用：
// #define ADDR_SHT40      0x44   // SHT40 温湿度（预留）
// #define ADDR_LTR390     0x53   // LTR390 环境光/UV（预留）

// ========== 7. 运行模式 ==========
// 运行模式（可通过后端动态配置，固件每次上传后会读取后端响应更新）
#define DEFAULT_RUN_MODE     "continuous" // "interval" = 定时唤醒, "continuous" = 连续运行
#define USE_WEATHER_PROXY    true         // true = 通过后端代理获取天气

// Deep Sleep 间隔（微秒）：2小时 = 7200000000，1小时 = 3600000000
#define SLEEP_INTERVAL_US    7200000000ULL

// 连续运行模式下的上传间隔（毫秒）
#define UPLOAD_INTERVAL_MS   10000

// WiFi 连接超时（毫秒）
#define WIFI_TIMEOUT_MS      15000

// ========== 8. 滤波与历史记录 ==========
#define FILTER_WINDOW  5    // 滑动平均窗口大小
#define HISTORY_LEN    24   // 干燥速率计算的历史记录长度

// ========== 9. WiFi 发射功率控制（降低峰值电流，缓解锂电池供电不足）==========
// 默认值 WIFI_POWER_11dBm 可降低约 60% 的 WiFi 峰值电流消耗
// 可选值（从强到弱）：WIFI_POWER_19_5dBm, WIFI_POWER_19dBm, WIFI_POWER_15dBm,
//                     WIFI_POWER_11dBm, WIFI_POWER_8_5dBm, WIFI_POWER_5dBm
// 如果 ESP32 离电脑/热点较远（>3米/隔墙），可提高到 WIFI_POWER_15dBm 或 WIFI_POWER_19dBm
#define WIFI_TX_POWER   WIFI_POWER_11dBm

// ========== 10. 温湿度与光照软校准 ==========
/*
  说明：AHT20 和 BH1750 是出厂校准的数字传感器，通常无需像土壤湿度那样
        做物理两点校准。但如果与标准仪器比存在系统偏差，可通过以下
        参数进行软校准。
  校准方法：
    1. 温度：与标准温度计并排放置 30 分钟，记录差值填入 TEMP_CAL_OFFSET
    2. 湿度：与标准湿度计比较，低湿和高湿各测一次，计算偏差和比例
    3. 光照：若传感器前有玻璃、亚克力遮挡等，估算透光率反推比例因子
  公式：
    校准后温度 = 原温度 + TEMP_CAL_OFFSET
    校准后湿度 = (原湿度 + HUM_CAL_OFFSET) * HUM_CAL_FACTOR
    校准后光照 = 原光照 * LIGHT_CAL_FACTOR
*/
#define TEMP_CAL_OFFSET    -4.0     // 温度偏差值 (°C)，AHT20 偏高则填负数【已精校】
#define HUM_CAL_OFFSET     0.0     // 湿度偏差值 (%)
#define HUM_CAL_FACTOR     1.0     // 湿度比例因子，>1 放大，<1 缩小
#define LIGHT_CAL_FACTOR   1.0     // 光照比例因子，如有玻璃遮挡等可填 1.15~1.25

#endif // CONFIG_H      // 包含防护结束
