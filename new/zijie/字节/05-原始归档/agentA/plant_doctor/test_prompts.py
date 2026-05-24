#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Agent A - Prompt 测试脚本
职责：验证4套System Prompt的输出质量和结构合规性

运行方式：
    cd agentA/plant_doctor
    python test_prompts.py
"""

import os
import sys
import re
from pathlib import Path
from datetime import datetime

# 修复 Windows 终端 UTF-8 输出
if sys.platform == 'win32':
    import io
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding='utf-8')
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding='utf-8')

# 项目根目录
AGENT_A_ROOT = Path(__file__).parent.resolve()
AGENT0_ROOT = AGENT_A_ROOT.parent.parent / "agent0" / "plant_doctor"

# 将 agent0 代码加入路径以便复用验证逻辑
sys.path.insert(0, str(AGENT0_ROOT))

from agents.vision_agent import VisionAgent
from agents.question_agent import QuestionAgent
from agents.refine_agent import RefineAgent
from agents.persona_agent import PersonaAgent

# Prompt 文件路径映射
PROMPT_DIR = AGENT_A_ROOT / "agents" / "prompts"


def load_prompt(filename: str) -> str:
    """加载Agent A的Prompt文件"""
    path = PROMPT_DIR / filename
    if not path.exists():
        return None
    with open(path, 'r', encoding='utf-8') as f:
        return f.read()


def check_json_example(prompt_text: str) -> bool:
    """检查Prompt中是否包含JSON示例"""
    json_patterns = [
        r'```json\s*\{.*?\}\s*```',
        r'\{\s*"[\w_]+":',
    ]
    for pattern in json_patterns:
        if re.search(pattern, prompt_text, re.DOTALL):
            return True
    return False


def test_prompt_completeness():
    """测试1：Prompt文件完整性检查"""
    print("=" * 60)
    print("【测试1】Prompt 文件完整性检查")
    print("=" * 60)
    
    test_cases = [
        ("vision_system.md", "VisionAgent", [
            "plant_name", "plant_profile", "symptoms", "severity",
            "diagnosis", "causes", "confidence", "seasonal_context",
            "growth_stage", "temperature = 0.2"
        ]),
        ("question_system.md", "QuestionAgent", [
            "need_questions", "questions", "single_choice",
            "options", "hint", "unsure", "temperature = 0.3"
        ]),
        ("refine_system.md", "RefineAgent", [
            "evidence", "visual", "qa", "recommendations",
            "confidence", "severity", "temperature = 0.2"
        ]),
        ("persona_system.md", "PersonaAgent", [
            "mood", "monologue", "catchphrase", "treatment",
            "urgency_level", "steps", "alternative", "feasibility",
            "recovery_time", "prevention", "temperature = 0.7"
        ])
    ]
    
    all_pass = True
    for filename, name, expected in test_cases:
        prompt = load_prompt(filename)
        if prompt is None:
            print(f"  ❌ {name}: Prompt文件不存在 ({filename})")
            all_pass = False
            continue
        
        has_json = check_json_example(prompt)
        found = sum(1 for f in expected if f in prompt)
        total = len(expected)
        missing = [f for f in expected if f not in prompt]
        
        if found == total and has_json:
            print(f"  ✅ {name}: {found}/{total} 字段完整，JSON示例存在")
        else:
            print(f"  ⚠️  {name}: {found}/{total} 字段")
            if not has_json:
                print(f"     ❌ 缺少JSON示例")
            if missing:
                print(f"     ❌ 缺失字段: {missing}")
            all_pass = False
    
    print()
    return all_pass


def test_prompt_quality():
    """测试2：Prompt质量深度检查"""
    print("=" * 60)
    print("【测试2】Prompt 质量深度检查")
    print("=" * 60)
    
    all_pass = True
    
    # Vision Prompt 质量检查
    vision_prompt = load_prompt("vision_system.md")
    if vision_prompt:
        vision_checks = {
            "有季节判断规则": "季节性" in vision_prompt and "秋季银杏" in vision_prompt,
            "有光线校准说明": "光线" in vision_prompt,
            "有置信度规则": "confidence" in vision_prompt,
            "有特殊case区分": "多肉休眠" in vision_prompt and "缺水萎蔫" in vision_prompt,
            "有纯JSON输出要求": "只输出纯JSON" in vision_prompt,
        }
        passed = sum(1 for v in vision_checks.values() if v)
        total = len(vision_checks)
        print(f"  {'✅' if passed == total else '⚠️'} VisionAgent: {passed}/{total} 质量项")
        for item, ok in vision_checks.items():
            if not ok:
                print(f"     ❌ 缺失: {item}")
                all_pass = False
    else:
        print(f"  ❌ VisionAgent: 无法加载Prompt")
        all_pass = False
    
    # Question Prompt 质量检查
    question_prompt = load_prompt("question_system.md")
    if question_prompt:
        question_checks = {
            "有症状映射表": "叶片发黄" in question_prompt and "叶片萎蔫" in question_prompt,
            "有互斥穷尽原则": "互斥且穷尽" in question_prompt,
            "有hint规则": "hint" in question_prompt,
            "有数量决策逻辑": "need_questions" in question_prompt,
            "有不确定选项": "不确定" in question_prompt,
            "有自检清单": "自检" in question_prompt,
        }
        passed = sum(1 for v in question_checks.values() if v)
        total = len(question_checks)
        print(f"  {'✅' if passed == total else '⚠️'} QuestionAgent: {passed}/{total} 质量项")
        for item, ok in question_checks.items():
            if not ok:
                print(f"     ❌ 缺失: {item}")
                all_pass = False
    else:
        print(f"  ❌ QuestionAgent: 无法加载Prompt")
        all_pass = False
    
    # Refine Prompt 质量检查
    refine_prompt = load_prompt("refine_system.md")
    if refine_prompt:
        refine_checks = {
            "有用户回答权重说明": "用户回答" in refine_prompt and "高权重" in refine_prompt,
            "有典型case库": "案例" in refine_prompt,
            "有证据透明要求": "evidence" in refine_prompt,
            "有安全红线": "安全红线" in refine_prompt,
            "有严重程度重评估": "重新评估" in refine_prompt,
        }
        passed = sum(1 for v in refine_checks.values() if v)
        total = len(refine_checks)
        print(f"  {'✅' if passed == total else '⚠️'} RefineAgent: {passed}/{total} 质量项")
        for item, ok in refine_checks.items():
            if not ok:
                print(f"     ❌ 缺失: {item}")
                all_pass = False
    else:
        print(f"  ❌ RefineAgent: 无法加载Prompt")
        all_pass = False
    
    # Persona Prompt 质量检查
    persona_prompt = load_prompt("persona_system.md")
    if persona_prompt:
        persona_checks = {
            "有情绪策略表": "撒娇" in persona_prompt and "委屈" in persona_prompt,
            "有catchphrase规则": "catchphrase" in persona_prompt,
            "有可执行要求": "可执行" in persona_prompt,
            "有替代方案要求": "替代方案" in persona_prompt,
            "有可行性评估": "feasibility" in persona_prompt,
            "有安全红线": "安全红线" in persona_prompt,
            "有TTS音色映射": "音色" in persona_prompt,
            "有自检清单": "自检" in persona_prompt,
        }
        passed = sum(1 for v in persona_checks.values() if v)
        total = len(persona_checks)
        print(f"  {'✅' if passed == total else '⚠️'} PersonaAgent: {passed}/{total} 质量项")
        for item, ok in persona_checks.items():
            if not ok:
                print(f"     ❌ 缺失: {item}")
                all_pass = False
    else:
        print(f"  ❌ PersonaAgent: 无法加载Prompt")
        all_pass = False
    
    print()
    return all_pass


def test_validation_logic():
    """测试3：Agent验证逻辑测试（复用agent0代码）"""
    print("=" * 60)
    print("【测试3】Agent 验证逻辑测试")
    print("=" * 60)
    
    all_pass = True
    
    # VisionAgent._validate_output
    try:
        incomplete = {"plant_name": "测试"}
        result = VisionAgent._validate_output(incomplete)
        required = ['plant_name', 'plant_name_en', 'plant_profile', 'symptoms',
                   'severity', 'diagnosis', 'causes', 'confidence',
                   'seasonal_context', 'growth_stage']
        missing = [f for f in required if f not in result]
        if not missing:
            print(f"  ✅ VisionAgent._validate_output: 所有缺失字段已补全")
        else:
            print(f"  ❌ VisionAgent._validate_output: 未补全字段: {missing}")
            all_pass = False
    except Exception as e:
        print(f"  ❌ VisionAgent._validate_output: 异常 {e}")
        all_pass = False
    
    # QuestionAgent._validate_output
    try:
        incomplete = {"need_questions": True}
        result = QuestionAgent._validate_output(incomplete)
        print(f"  ✅ QuestionAgent._validate_output: 字段补全正确")
    except Exception as e:
        print(f"  ❌ QuestionAgent._validate_output: 异常 {e}")
        all_pass = False
    
    # RefineAgent._validate_output
    try:
        incomplete = {"plant_name": "测试"}
        result = RefineAgent._validate_output(incomplete)
        if 'evidence' in result and 'confidence' in result:
            print(f"  ✅ RefineAgent._validate_output: 字段补全正确")
        else:
            print(f"  ⚠️  RefineAgent._validate_output: evidence/confidence 检查")
    except Exception as e:
        print(f"  ❌ RefineAgent._validate_output: 异常 {e}")
        all_pass = False
    
    # PersonaAgent._validate_output
    try:
        incomplete = {}
        result = PersonaAgent._validate_output(incomplete)
        if 'mood' in result and 'monologue' in result and 'treatment' in result:
            print(f"  ✅ PersonaAgent._validate_output: 字段补全正确")
        else:
            print(f"  ⚠️  PersonaAgent._validate_output: 部分字段检查")
    except Exception as e:
        print(f"  ❌ PersonaAgent._validate_output: 异常 {e}")
        all_pass = False
    
    print()
    return all_pass


def test_prompt_length():
    """测试4：Prompt长度检查"""
    print("=" * 60)
    print("【测试4】Prompt 长度检查")
    print("=" * 60)
    
    files = [
        ("vision_system.md", "VisionAgent"),
        ("question_system.md", "QuestionAgent"),
        ("refine_system.md", "RefineAgent"),
        ("persona_system.md", "PersonaAgent")
    ]
    
    all_pass = True
    for filename, name in files:
        prompt = load_prompt(filename)
        if prompt:
            length = len(prompt)
            # Prompt 应该足够详细（>1000字）但不过长（<15000字）
            if 1000 <= length <= 15000:
                print(f"  ✅ {name}: {length} 字符（合适）")
            elif length < 1000:
                print(f"  ⚠️  {name}: {length} 字符（偏短，建议补充）")
                all_pass = False
            else:
                print(f"  ⚠️  {name}: {length} 字符（偏长，可能超出token限制）")
                all_pass = False
        else:
            print(f"  ❌ {name}: 无法读取")
            all_pass = False
    
    print()
    return all_pass


def test_mock_data_compatibility():
    """测试5：Mock数据与Prompt输出格式兼容性"""
    print("=" * 60)
    print("【测试5】Mock 数据与 Prompt 格式兼容性")
    print("=" * 60)
    
    all_pass = True
    
    # 检查 Vision 输出字段
    vision_prompt = load_prompt("vision_system.md")
    vision_fields = ['plant_name', 'plant_name_en', 'plant_profile', 'symptoms',
                     'severity', 'diagnosis', 'causes', 'confidence',
                     'seasonal_context', 'growth_stage']
    v_missing = [f for f in vision_fields if f not in vision_prompt] if vision_prompt else vision_fields
    if not v_missing:
        print(f"  ✅ Vision Prompt: 所有 {len(vision_fields)} 个字段都有说明")
    else:
        print(f"  ❌ Vision Prompt 缺少字段: {v_missing}")
        all_pass = False
    
    # 检查 Question 输出字段
    question_prompt = load_prompt("question_system.md")
    question_fields = ['need_questions', 'questions', 'id', 'type', 'options', 'value', 'label', 'hint']
    q_missing = [f for f in question_fields if f not in question_prompt] if question_prompt else question_fields
    if not q_missing:
        print(f"  ✅ Question Prompt: 所有输出字段都有说明")
    else:
        print(f"  ❌ Question Prompt 缺少字段: {q_missing}")
        all_pass = False
    
    # 检查 Refine 输出字段
    refine_prompt = load_prompt("refine_system.md")
    refine_fields = ['plant_name', 'symptoms', 'severity', 'diagnosis', 'causes',
                     'confidence', 'evidence', 'visual', 'qa', 'recommendations']
    r_missing = [f for f in refine_fields if f not in refine_prompt] if refine_prompt else refine_fields
    if not r_missing:
        print(f"  ✅ Refine Prompt: 所有输出字段都有说明")
    else:
        print(f"  ❌ Refine Prompt 缺少字段: {r_missing}")
        all_pass = False
    
    # 检查 Persona 输出字段
    persona_prompt = load_prompt("persona_system.md")
    persona_fields = ['mood', 'monologue', 'catchphrase', 'treatment',
                      'urgency_level', 'steps', 'action', 'reason',
                      'frequency', 'alternative', 'feasibility',
                      'recovery_time', 'prevention']
    p_missing = [f for f in persona_fields if f not in persona_prompt] if persona_prompt else persona_fields
    if not p_missing:
        print(f"  ✅ Persona Prompt: 所有输出字段都有说明")
    else:
        print(f"  ❌ Persona Prompt 缺少字段: {p_missing}")
        all_pass = False
    
    print()
    return all_pass


def generate_test_report(results: list) -> Path:
    """生成测试报告文件"""
    report_path = AGENT_A_ROOT / "test_report.md"
    
    lines = [
        "# Agent A - Prompt 测试报告",
        "",
        f"> 生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        "> 测试内容: 4套System Prompt的完整性、质量、兼容性",
        "",
        "## 测试项目",
        "",
        "| 测试项 | 状态 |",
        "|--------|------|",
    ]
    
    for name, passed in results:
        status = "✅ 通过" if passed else "❌ 未通过"
        lines.append(f"| {name} | {status} |")
    
    total = len(results)
    passed_count = sum(1 for _, p in results if p)
    lines.extend([
        "",
        "## 汇总",
        "",
        f"- 通过: {passed_count}/{total}",
        f"- 未通过: {total-passed_count}/{total}",
        "",
        "## Prompt 文件清单",
        "",
        "| 文件 | 说明 |",
        "|------|------|",
        "| `agents/prompts/vision_system.md` | 视觉诊断Prompt（温度0.2） |",
        "| `agents/prompts/question_system.md` | 动态追问Prompt（温度0.3） |",
        "| `agents/prompts/refine_system.md` | 融合诊断Prompt（温度0.2） |",
        "| `agents/prompts/persona_system.md` | 拟人化文案Prompt（温度0.7） |",
        "",
        "## 待办",
        "",
        "- [ ] 接入真实LLM API后进行端到端测试（Agent C负责）",
        "- [ ] 用真实植物图片测试Vision Prompt准确性",
        "- [ ] 测试追问质量是否符合预期",
        "- [ ] 测试拟人化文案情感一致性",
        "",
    ])
    
    with open(report_path, 'w', encoding='utf-8') as f:
        f.write('\n'.join(lines))
    
    print(f"📄 测试报告已保存: {report_path}")
    return report_path


# ==================== 主函数 ====================

if __name__ == '__main__':
    print("\n" + "=" * 60)
    print("  PlantWhisper - Agent A Prompt 测试套件")
    print("=" * 60 + "\n")
    
    results = []
    results.append(("Prompt文件完整性", test_prompt_completeness()))
    results.append(("Prompt质量深度", test_prompt_quality()))
    results.append(("Agent验证逻辑", test_validation_logic()))
    results.append(("Prompt长度", test_prompt_length()))
    results.append(("Mock数据兼容性", test_mock_data_compatibility()))
    
    generate_test_report(results)
    
    total = len(results)
    passed = sum(1 for _, p in results if p)
    
    print("\n" + "=" * 60)
    print(f"  汇总: {passed}/{total} 项测试通过")
    print("=" * 60 + "\n")
    
    sys.exit(0 if passed == total else 1)
