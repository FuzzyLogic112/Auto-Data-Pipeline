import csv
import math
from datetime import datetime
from pathlib import Path

import pandas as pd
import requests

# 1. 设定我们要抓取的数据接口 (这里以免费获取东京实时天气为例)
# 【核心修改点 1】: 在 URL 末尾增加了 &timezone=Asia/Tokyo 
# 这会强制 API 直接返回东京当地时间，而不是零时区的 UTC 时间。
# （如果你抓取的是中国城市，可以改为 timezone=Asia/Shanghai）
url = "https://api.open-meteo.com/v1/forecast?latitude=35.6895&longitude=139.6917&current_weather=true&timezone=Asia/Tokyo"


def main(file_name="weather_data.csv"):
    print("🔄 正在向气象接口发送请求...")
    response = requests.get(url, timeout=30)
    response.raise_for_status()
    weather = response.json()['current_weather']

    # 2. 先校验观测值，避免把缺失或无效的数据写成空白单元格。
    temp = weather['temperature']
    windspeed = weather['windspeed']
    for value in (temp, windspeed):
        if type(value) not in (int, float) or not math.isfinite(value):
            raise ValueError("温度或风速不是有效数值")

    time_str = weather['time']
    parsed_time = datetime.strptime(time_str, "%Y-%m-%dT%H:%M")
    formatted_time = parsed_time.strftime("%Y-%m-%d %H:%M:%S")

    # 3. 将数据打包成 Pandas 的 DataFrame (表格格式)
    df_new = pd.DataFrame({
        'Date': [formatted_time],
        'Temperature_C': [temp],
        'WindSpeed_kmh': [windspeed]
    })

    # 4. 按观测时间去重，兼容早期 CSV 中保留 T 的时间格式。
    path = Path(file_name)
    existing = path.read_text(encoding="utf-8-sig") if path.exists() else ""
    if existing:
        rows = csv.DictReader(existing.splitlines())
        if rows.fieldnames != list(df_new.columns):
            raise ValueError("CSV 表头不匹配，请先检查已有文件")
        if any(row['Date'] in (formatted_time, time_str) for row in rows):
            print(f"已保存 {formatted_time} 的观测，跳过重复写入。")
            return

    with path.open("a", encoding="utf-8", newline="") as output:
        if existing and not existing.endswith("\n"):
            output.write("\n")
        df_new.to_csv(output, header=not existing, index=False)
    print(f"✅ 已保存 {formatted_time} 的观测，温度: {temp}℃, 风速: {windspeed}km/h")


if __name__ == "__main__":
    main()
