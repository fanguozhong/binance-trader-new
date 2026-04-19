"""
测试联通云模型情感分析 API 返回格式
"""

import requests
import json
import re
from config.config import CONFIG

def test_sentiment_analysis():
    """测试情感分析 API"""
    test_cases = [
        ("Bitcoin is going to the moon! This is a huge pump, buy now!", "positive"),
        ("The market is crashing, everyone is selling, it's a disaster.", "negative"),
        ("The price of BTC is $60,000 today.", "neutral"),
    ]
    
    for test_text, expected in test_cases:
        result = run_sentiment_test(test_text, expected)
        assert result is not None, f"Failed to get result for: {test_text}"

def run_sentiment_test(test_text: str, expected: str = None):
    """测试情感分析 API
    
    Args:
        test_text: 测试文本
        expected: 期望的情感倾向 (positive/negative/neutral)
    """
    print(f"\n测试文本：{test_text}")
    if expected:
        print(f"期望情感：{expected}")
    
    payload = {
        'model': 'Qwen3-235B-A22B',
        'messages': [
            {"role": "user", "content": f"请分析以下文本的情感倾向，只输出 JSON：{{\"sentiment\": \"positive/negative/neutral\", \"confidence\": 0.0-1.0}}。文本：{test_text}"}
        ]
    }
    
    headers = {
        'Authorization': f'Bearer {CONFIG.model_key}' if CONFIG.model_key else '',
        'Content-Type': 'application/json'
    }
    
    try:
        # 不使用模型 API key 的情况下直接调用
        response = requests.post(
            CONFIG.model_api,
            headers=headers,
            json=payload,
            verify=False  # 跳过 SSL 验证
        )
        print("状态码:", response.status_code)
        print("原始响应:", response.text[:500])
        
        # 尝试解析
        result = response.json()
        if 'choices' in result and len(result['choices']) > 0:
            content = result['choices'][0]['message']['content']
            print("模型输出:", content)
            
            # 提取 JSON
            json_str = re.search(r'\{.*?\}', content, re.DOTALL)
            if json_str:
                sentiment_data = json.loads(json_str.group())
                print("解析后的情感数据:", sentiment_data)
                return sentiment_data
            else:
                print("未在输出中找到 JSON 结构")
        else:
            print("API 响应中无有效内容")
        
    except requests.exceptions.SSLError as e:
        print(f"SSL 错误 (已降级处理): {e}")
    except Exception as e:
        print(f"请求失败：{e}")
    
    return None


if __name__ == '__main__':
    print("=" * 50)
    print("情感分析 API 测试")
    print("=" * 50)
    
    # 测试正面情感
    print("\n[测试 1] 正面情感")
    run_sentiment_test(
        "Bitcoin is going to the moon! This is a huge pump, buy now!",
        "positive"
    )
    
    # 测试负面情感
    print("\n[测试 2] 负面情感")
    run_sentiment_test(
        "The market is crashing, everyone is selling, it's a disaster.",
        "negative"
    )
    
    # 测试中性情感
    print("\n[测试 3] 中性情感")
    run_sentiment_test(
        "The price of BTC is $60,000 today.",
        "neutral"
    )
    
    print("\n" + "=" * 50)
    print("测试完成")
    print("=" * 50)
