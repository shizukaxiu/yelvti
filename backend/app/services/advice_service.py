"""
叶绿体 · 浇水建议服务

提供基于传感器数据和 LLM 的浇水建议生成。
支持本地 fallback 逻辑；如配置 LLM，则优先调用大模型。
"""

import json
import re
import time
import traceback
from typing import Dict, Optional, Tuple

import httpx

from app.config import get_config
from app.extensions import get_advice_cache_lock
from app.models import db_conn
from app.services.pump_service import check_pump_cooldown
from app.services.weather_service import get_cached_forecast, summarize_rain_chance
from app.weather import summarize_rain_chance as _summarize_rain_chance

_config = get_config()

# 尝试导入 openai 库，如未安装则优雅降级
try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

# 内存缓存
_ADVICE_CACHE = {
    "advice": None,
    "timestamp": 0,
    "sensor_key": "",
}


def _get_cache_key(row: Optional[Dict]) -> str:
    """基于传感器数据生成缓存键。"""
    if not row:
        return ""
    return (
        f"{row.get('soil_moisture', 0):.0f}|"
        f"{row.get('temperature', 0):.0f}|"
        f"{row.get('humidity', 0):.0f}|"
        f"{row.get('pwdi', 0):.0f}"
    )


def _get_advice_cache():
    with get_advice_cache_lock():
        return dict(_ADVICE_CACHE)


def _set_advice_cache(advice, timestamp, sensor_key):
    with get_advice_cache_lock():
        _ADVICE_CACHE["advice"] = advice
        _ADVICE_CACHE["timestamp"] = timestamp
        _ADVICE_CACHE["sensor_key"] = sensor_key


def _sanitize_cooling_text(text: str) -> str:
    """清理 LLM 可能编造的错误冷却时间描述。"""
    if not text:
        return text
    text = re.sub(
        r"约?\d+\s*分钟\s*后?[再才]?\s*(?:评估|浇水|尝试|操作|执行)?",
        f"{_config.PUMP_COOLDOWN_SEC}秒冷却保护结束后",
        text,
    )
    text = re.sub(
        r"(?:冷却保护|保护期|冷却期)\s*约?\d+\s*分钟",
        f"{_config.PUMP_COOLDOWN_SEC}秒冷却保护",
        text,
    )
    return text


def _fallback_advice(plant: str, row: Dict, can_pump: bool, cooldown_reason: str) -> Dict:
    """本地 fallback 建议逻辑。"""
    sm = row.get("soil_moisture", 50)
    temp = row.get("temperature", 25)
    hum = row.get("humidity", 50)
    dry = row.get("dry_rate", 0)
    pwdi = row.get("pwdi", 50)
    et0 = row.get("et0_mm_day", 0)
    vpd = row.get("vpd_kpa", 0)
    urgency = row.get("urgency_level", "watch")

    if urgency == "urgent" or sm < 30:
        water = True
        amount = "30-50ml"
        best_time = "今晚 20:00 前"
        pump_duration = 5
        text = (
            f"【紧急】{plant} 的土壤湿度已降至 {sm:.1f}%，"
            f"综合水分需求指数(PWDI)为 {pwdi:.0f}，根系区域偏干。"
            f"建议今晚浇透水一次（约 {amount}），放置于通风处。"
            f"当前蒸散发速率 {et0:.2f}mm/天，注意持续观察。"
        )
    elif urgency == "moderate" or sm < 50:
        water = True
        amount = "20-30ml"
        best_time = "明天早晨"
        pump_duration = 3
        text = (
            f"{plant} 当前土壤湿度为 {sm:.1f}%，PWDI {pwdi:.0f}，处于中等偏干水平。"
            f"建议明天早晨大量补水（{amount}），避免正午高温时浇水。"
            f"当前室温 {temp:.1f}℃，湿度 {hum:.1f}%，VPD {vpd:.2f}kPa。"
        )
    else:
        water = False
        amount = "0ml"
        best_time = "暂不需要"
        pump_duration = 0
        text = (
            f"{plant} 的土壤湿度充足（{sm:.1f}%），PWDI {pwdi:.0f}，目前无需浇水。"
            f"干燥速率约为 {dry:.1f}%/天，预计还可维持 2-3 天。"
        )

    if water and not can_pump:
        water = False
        pump_duration = 0
        text += f"\n⚠️ {cooldown_reason}，已暂停本次自动浇水。"

    return {
        "water": water,
        "amount": amount,
        "best_time": best_time,
        "text": text,
        "pump_duration": pump_duration,
        "source": "fallback",
    }


def _load_llm_config() -> Tuple[Optional[str], Optional[str], Optional[str], Optional[str]]:
    """优先读取数据库中的 LLM 配置，否则回退到环境变量。"""
    with db_conn() as conn:
        c = conn.cursor()
        c.execute("SELECT provider, api_key, base_url, model, enabled FROM llm_config ORDER BY id DESC LIMIT 1")
        cfg_row = c.fetchone()

    if cfg_row and cfg_row["enabled"] and cfg_row["api_key"]:
        return (
            cfg_row["provider"] or "custom",
            cfg_row["api_key"],
            cfg_row["base_url"] or "https://api.openai.com/v1",
            cfg_row["model"] or "gpt-3.5-turbo",
        )

    return (
        "custom",
        _config.LLM_API_KEY or None,
        _config.LLM_BASE_URL or "https://api.openai.com/v1",
        _config.LLM_MODEL or "gpt-3.5-turbo",
    )


def _build_prompt(plant: str, row: Dict, forecast: Optional[list], can_pump: bool, cooldown_reason: str) -> str:
    """构建给大模型的 Prompt。"""
    sm = row.get("soil_moisture", 50)
    temp = row.get("temperature", 25)
    hum = row.get("humidity", 50)
    dry = row.get("dry_rate", 0)
    light = row.get("light", 0)
    pwdi = row.get("pwdi", 50)
    et0 = row.get("et0_mm_day", 0)
    vpd = row.get("vpd_kpa", 0)
    urgency = row.get("urgency_level", "watch")

    rain_info = ""
    if forecast:
        ri = summarize_rain_chance(forecast)
        rain_info = f"\n未来3天天气预报：{ri['rain_summary']}，总降水量 {ri['total_rainfall_mm']}mm。"

    cooldown_hint = ""
    if not can_pump:
        cooldown_hint = f"\n⚠️ {cooldown_reason}，因此本次不建议启动水泵，即使土壤偏干也请先观察。"

    return f"""你是一位拥有20年经验的植物养护专家。请根据以下多源传感器融合数据，为 **{plant}** 做出精准的浇水决策。

【植物信息】
- 植物名称：{plant}

【融合传感器数据】
- 土壤湿度（根系区域）：{sm:.1f}%
- 温度：{temp:.1f}°C
- 空气湿度：{hum:.1f}%
- 光照强度：{light:.1f} lux
- 24小时干燥速率：{dry:.1f}%/天
- 综合水分需求指数(PWDI)：{pwdi:.0f}/100（越高越需浇水）
- 蒸散发参考速率(ET₀)：{et0:.2f} mm/天
- 饱和水汽压差(VPD)：{vpd:.2f} kPa（越高蒸腾越强）
- 紧迫等级：{urgency}
{rain_info}{cooldown_hint}

【决策要求】
1. 综合以上所有指标，判断是否建议浇水（water: true/false）
2. 如果建议浇水，给出建议水量（amount，如"20-30ml"）和最佳浇水时间（best_time）
3. 给出一段自然的中文养护建议（text，专业且易懂，100-200字）
4. 建议中必须包含：植物名称、判断原因分析、是否浇水的明确结论
5. 如果建议浇水，给出水泵开启持续时间秒数（pump_duration，整数，1-8秒）
6. 考虑天气预报：如果未来1-2天有雨，可适当减少浇水量或推迟
7. 系统设置了 {_config.PUMP_COOLDOWN_SEC} 秒的水泵冷却保护：若系统提示冷却保护中，则必须设置 water=false，pump_duration=0
8. 【重要约束】系统冷却保护时间为严格的 {_config.PUMP_COOLDOWN_SEC} 秒。你的建议文本（text 字段）中禁止编造冷却等待时间，禁止出现"约X分钟后"、"X分钟后再评估"、"冷却保护X分钟"等任何包含"分钟"的错误表述。如果系统提示冷却保护中，只需简洁说明"系统冷却保护中，本次暂不浇水"即可，不要编造具体等待时长。

【输出格式】
请严格按以下 JSON 格式返回，不要包含 markdown 代码块标记，只返回纯 JSON：
{{"water": bool, "amount": str, "best_time": str, "text": str, "pump_duration": int}}
"""


def _parse_llm_json(content: str) -> Optional[Dict]:
    """多层 JSON 解析容错。"""
    result = None

    try:
        result = json.loads(content)
    except json.JSONDecodeError:
        pass

    if result is None and content.startswith("```"):
        cleaned = re.sub(r"^```(?:json)?\s*", "", content, flags=re.IGNORECASE)
        cleaned = re.sub(r"\s*```$", "", cleaned)
        try:
            result = json.loads(cleaned)
        except json.JSONDecodeError:
            pass

    if result is None:
        m = re.search(r"\{.*\}", content, re.DOTALL)
        if m:
            try:
                result = json.loads(m.group(0))
            except json.JSONDecodeError:
                pass

    if result is None:
        cleaned = content.replace("“", '"').replace("”", '"').replace("‘", "'").replace("’", "'")
        cleaned = re.sub(r",(\s*[}\]])", r"\1", cleaned)
        m = re.search(r"\{.*\}", cleaned, re.DOTALL)
        if m:
            try:
                result = json.loads(m.group(0))
            except json.JSONDecodeError:
                pass

    return result


def _call_llm_advice(plant: str, row: Dict, forecast: Optional[list] = None) -> Tuple[Optional[Dict], Optional[str]]:
    """调用大模型生成建议。"""
    provider, api_key, base_url, model = _load_llm_config()

    if not api_key:
        return None, "API Key 未配置，请先在网页端配置大模型或在 .env 中设置 LLM_API_KEY"
    if OpenAI is None:
        return None, "openai 库未安装，请先执行: pip install openai"

    can_pump, cooldown_reason = check_pump_cooldown()
    prompt = _build_prompt(plant, row, forecast, can_pump, cooldown_reason)

    http_client = None
    try:
        http_client = httpx.Client()
        client = OpenAI(
            api_key=api_key,
            base_url=base_url,
            timeout=3.0,
            max_retries=0,
            http_client=http_client,
        )
        resp = client.chat.completions.create(
            model=model,
            messages=[
                {
                    "role": "system",
                    "content": "你是一个专业的植物养护助手，只输出合法的 JSON。你的建议需要结合植物生物学特性、环境物理学指标和天气预报。",
                },
                {"role": "user", "content": prompt},
            ],
            temperature=0.4,
            max_tokens=400,
        )
        raw_content = resp.choices[0].message.content
        if raw_content is None:
            return None, "模型返回空内容"

        content = raw_content.strip()
        result = _parse_llm_json(content)
        if result is None:
            print(f"[LLM Error] JSON 解析失败，原始内容前300字符:\n{content[:300]}")
            return None, "JSON 解析失败，模型返回格式不正确"

        result["source"] = "llm"
        result.setdefault("water", False)
        result.setdefault("amount", "0ml")
        result.setdefault("best_time", "暂不需要")
        result.setdefault("text", "")
        result.setdefault("pump_duration", 0)

        # 强制遵守冷却保护
        if result.get("water") and not can_pump:
            result["water"] = False
            result["pump_duration"] = 0
            result["text"] += f"\n⚠️ {cooldown_reason}，已暂停本次浇水。"

        result["text"] = _sanitize_cooling_text(result.get("text", ""))
        return result, None

    except Exception as e:
        err_msg = str(e)
        if any(k in err_msg.lower() for k in ["authentication", "api key", "auth", "401"]):
            error_msg = f"API Key 认证失败，请检查 Key 是否正确。提供商: {provider}, 模型: {model}"
        elif any(k in err_msg.lower() for k in ["timeout", "timed out", "connect"]):
            error_msg = f"网络连接超时或失败，请检查网络。base_url: {base_url}"
        elif any(k in err_msg.lower() for k in ["model", "not found", "does not exist"]):
            error_msg = f"模型名称错误或不可用。当前模型: {model}"
        elif "rate limit" in err_msg.lower() or "429" in err_msg:
            error_msg = "请求过于频繁，触发速率限制。请稍后再试。"
        elif any(k in err_msg.lower() for k in ["credit", "billing", "balance", "额度"]):
            error_msg = "账户余额不足或额度已用完，请充值。"
        else:
            error_msg = f"API 调用异常: {e}"
        print(f"[LLM Error] {error_msg}")
        traceback.print_exc()
        return None, error_msg
    finally:
        if http_client:
            http_client.close()


def generate_advice(
    plant: str,
    row: Optional[Dict],
    forecast: Optional[list] = None,
    use_cache: bool = True,
    force_refresh: bool = False,
) -> Tuple[Dict, Optional[str]]:
    """
    生成浇水建议。
    返回 (advice_dict, error_msg)。
    """
    if not row:
        return {
            "water": False,
            "amount": "0ml",
            "best_time": "未知",
            "text": "暂无传感器数据，请确认设备已通电并插入花盆土壤中。",
            "pump_duration": 0,
            "source": "fallback",
        }, None

    can_pump, cooldown_reason = check_pump_cooldown()

    now = int(time.time())
    sensor_key = _get_cache_key(row)

    if use_cache and not force_refresh:
        cache = _get_advice_cache()
        if (
            cache["advice"]
            and cache["sensor_key"] == sensor_key
            and (now - cache["timestamp"]) < _config.LLM_ADVICE_CACHE_TTL
        ):
            return cache["advice"], None

    llm_result, llm_error = _call_llm_advice(plant, row, forecast)
    if llm_result:
        _set_advice_cache(llm_result, now, sensor_key)
        return llm_result, None

    advice = _fallback_advice(plant, row, can_pump, cooldown_reason)
    _set_advice_cache(advice, now, sensor_key)
    return advice, llm_error


def clear_advice_cache():
    """清空建议缓存。"""
    _set_advice_cache(None, 0, "")
