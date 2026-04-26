# -*- coding: utf-8 -*-
"""
工程项目管理技能
支持项目管理、任务管理、合同管理、收支记录
"""
import json
import os
import uuid
from pathlib import Path
from datetime import datetime

# 数据目录
DATA_DIR = Path(__file__).parent / "data"
DATA_DIR.mkdir(exist_ok=True)

# 数据文件
PROJECTS_FILE = DATA_DIR / "projects.json"
TASKS_FILE = DATA_DIR / "tasks.json"
CONTRACTS_FILE = DATA_DIR / "contracts.json"
TRANSACTIONS_FILE = DATA_DIR / "transactions.json"


def _load_json(file_path, default=[]):
    """加载JSON文件"""
    if file_path.exists():
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except:
            pass
    return default


def _save_json(file_path, data):
    """保存JSON文件"""
    with open(file_path, 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


# ==================== 项目管理 ====================

def create_project(name, category="建筑工程", budget=0, status="进行中"):
    """创建项目"""
    projects = _load_json(PROJECTS_FILE)
    for p in projects:
        if p['name'] == name:
            return f"[错误] 项目'{name}'已存在"
    
    project = {
        "id": str(uuid.uuid4())[:8],
        "name": name,
        "category": category,
        "budget": budget,
        "status": status,
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    }
    projects.append(project)
    _save_json(PROJECTS_FILE, projects)
    return f"[成功] 项目'{name}'已创建（类别：{category}，预算：{budget}万）"


def list_projects():
    """列出所有项目"""
    projects = _load_json(PROJECTS_FILE)
    if not projects:
        return "[空] 暂无项目，请先创建项目"
    
    lines = ["📋 项目列表：", ""]
    for i, p in enumerate(projects, 1):
        lines.append(f"{i}. {p['name']}")
        lines.append(f"   类别：{p['category']} | 预算：{p['budget']}万 | 状态：{p['status']}")
        lines.append(f"   ID：{p['id']} | 创建时间：{p['created_at'][:10]}")
        lines.append("")
    return "\n".join(lines)


def get_project(name):
    """获取项目详情"""
    projects = _load_json(PROJECTS_FILE)
    for p in projects:
        if p['name'] == name:
            tasks = _load_json(TASKS_FILE)
            contracts = _load_json(CONTRACTS_FILE)
            transactions = _load_json(TRANSACTIONS_FILE)
            
            project_tasks = [t for t in tasks if t.get('project_name') == name]
            project_contracts = [c for c in contracts if c.get('project_name') == name]
            project_txs = [tx for tx in transactions if tx.get('project_name') == name]
            
            income = sum(tx['amount'] for tx in project_txs if tx['type'] == '收入')
            expense = sum(tx['amount'] for tx in project_txs if tx['type'] == '支出')
            
            lines = [
                f"📁 项目详情：{p['name']}",
                f"类别：{p['category']}",
                f"预算：{p['budget']}万",
                f"状态：{p['status']}",
                f"创建时间：{p['created_at'][:10]}",
                f"任务数：{len(project_tasks)}",
                f"合同数：{len(project_contracts)}",
                f"累计收入：{income}万",
                f"累计支出：{expense}万",
                f"当前利润：{income - expense}万",
            ]
            return "\n".join(lines)
    return f"[错误] 项目'{name}'不存在"


def update_project(name, **fields):
    """更新项目"""
    projects = _load_json(PROJECTS_FILE)
    for i, p in enumerate(projects):
        if p['name'] == name:
            for key, value in fields.items():
                if key in ['name', 'category', 'budget', 'status']:
                    projects[i][key] = value
            projects[i]['updated_at'] = datetime.now().isoformat()
            _save_json(PROJECTS_FILE, projects)
            return f"[成功] 项目'{name}'已更新"
    return f"[错误] 项目'{name}'不存在"


def delete_project(name):
    """删除项目"""
    projects = _load_json(PROJECTS_FILE)
    new_projects = [p for p in projects if p['name'] != name]
    if len(new_projects) == len(projects):
        return f"[错误] 项目'{name}'不存在"
    _save_json(PROJECTS_FILE, new_projects)
    
    # 同时删除关联的任务、合同、收支
    tasks = _load_json(TASKS_FILE)
    _save_json(TASKS_FILE, [t for t in tasks if t.get('project_name') != name])
    
    contracts = _load_json(CONTRACTS_FILE)
    _save_json(CONTRACTS_FILE, [c for c in contracts if c.get('project_name') != name])
    
    transactions = _load_json(TRANSACTIONS_FILE)
    _save_json(TRANSACTIONS_FILE, [tx for tx in transactions if tx.get('project_name') != name])
    
    return f"[成功] 项目'{name}'及关联数据已删除"


# ==================== 任务管理 ====================

def create_task(title, project_name=None, priority="中", deadline=None, description=""):
    """创建任务"""
    # 验证项目存在
    if project_name:
        projects = _load_json(PROJECTS_FILE)
        if not any(p['name'] == project_name for p in projects):
            return f"[错误] 项目'{project_name}'不存在，请先创建项目"
    
    tasks = _load_json(TASKS_FILE)
    task = {
        "id": str(uuid.uuid4())[:8],
        "title": title,
        "project_name": project_name,
        "priority": priority,
        "deadline": deadline,
        "description": description,
        "status": "待处理",
        "created_at": datetime.now().isoformat(),
        "updated_at": datetime.now().isoformat()
    }
    tasks.append(task)
    _save_json(TASKS_FILE, tasks)
    msg = f"[成功] 任务'{title}'已创建"
    if project_name:
        msg += f"，所属项目：{project_name}"
    return msg


def list_tasks(project_name=None, status=None):
    """列出任务"""
    tasks = _load_json(TASKS_FILE)
    
    if project_name:
        tasks = [t for t in tasks if t.get('project_name') == project_name]
    if status:
        tasks = [t for t in tasks if t.get('status') == status]
    
    if not tasks:
        return "[空] 暂无任务"
    
    lines = [f"📝 任务列表（{len(tasks)}个）：", ""]
    for i, t in enumerate(tasks, 1):
        lines.append(f"{i}. {t['title']}")
        lines.append(f"   优先级：{t['priority']} | 状态：{t['status']} | 截止：{t.get('deadline', '未设置')}")
        if t.get('project_name'):
            lines.append(f"   项目：{t['project_name']}")
        lines.append("")
    return "\n".join(lines)


def update_task(task_id, **fields):
    """更新任务"""
    tasks = _load_json(TASKS_FILE)
    for i, t in enumerate(tasks):
        if t['id'] == task_id:
            for key, value in fields.items():
                if key in ['title', 'project_name', 'priority', 'deadline', 'description', 'status']:
                    tasks[i][key] = value
            tasks[i]['updated_at'] = datetime.now().isoformat()
            _save_json(TASKS_FILE, tasks)
            return f"[成功] 任务已更新"
    return f"[错误] 任务ID不存在"


def delete_task(task_id):
    """删除任务"""
    tasks = _load_json(TASKS_FILE)
    new_tasks = [t for t in tasks if t['id'] != task_id]
    if len(new_tasks) == len(tasks):
        return f"[错误] 任务ID不存在"
    _save_json(TASKS_FILE, new_tasks)
    return "[成功] 任务已删除"


# ==================== 合同管理 ====================

def create_contract(name, party_a, party_b, amount, project_name=None, contract_type="采购合同"):
    """录入合同"""
    contracts = _load_json(CONTRACTS_FILE)
    contract = {
        "id": str(uuid.uuid4())[:8],
        "name": name,
        "party_a": party_a,
        "party_b": party_b,
        "amount": amount,
        "project_name": project_name,
        "contract_type": contract_type,
        "status": "执行中",
        "created_at": datetime.now().isoformat()
    }
    contracts.append(contract)
    _save_json(CONTRACTS_FILE, contracts)
    
    msg = f"[成功] 合同'{name}'已录入"
    msg += f"\n甲方：{party_a} | 乙方：{party_b}"
    msg += f"\n金额：{amount}万 | 类型：{contract_type}"
    if project_name:
        msg += f"\n关联项目：{project_name}"
    return msg


def list_contracts(project_name=None):
    """列出合同"""
    contracts = _load_json(CONTRACTS_FILE)
    
    if project_name:
        contracts = [c for c in contracts if c.get('project_name') == project_name]
    
    if not contracts:
        return "[空] 暂无合同"
    
    total = sum(c['amount'] for c in contracts)
    lines = [f"📜 合同列表（{len(contracts)}份），总金额：{total}万：", ""]
    for i, c in enumerate(contracts, 1):
        lines.append(f"{i}. {c['name']}")
        lines.append(f"   {c['party_a']} ↔ {c['party_b']}")
        lines.append(f"   金额：{c['amount']}万 | 类型：{c['contract_type']} | 状态：{c['status']}")
        lines.append("")
    return "\n".join(lines)


def update_contract(contract_id, **fields):
    """更新合同"""
    contracts = _load_json(CONTRACTS_FILE)
    for i, c in enumerate(contracts):
        if c['id'] == contract_id:
            for key, value in fields.items():
                if key in ['name', 'party_a', 'party_b', 'amount', 'project_name', 'contract_type', 'status']:
                    contracts[i][key] = value
            _save_json(CONTRACTS_FILE, contracts)
            return f"[成功] 合同已更新"
    return f"[错误] 合同ID不存在"


def delete_contract(contract_id):
    """删除合同"""
    contracts = _load_json(CONTRACTS_FILE)
    new_contracts = [c for c in contracts if c['id'] != contract_id]
    if len(new_contracts) == len(contracts):
        return f"[错误] 合同ID不存在"
    _save_json(CONTRACTS_FILE, new_contracts)
    return "[成功] 合同已删除"


# ==================== 收支管理 ====================

def create_transaction(tx_type, amount, description="", project_name=None):
    """记录收支"""
    transactions = _load_json(TRANSACTIONS_FILE)
    transaction = {
        "id": str(uuid.uuid4())[:8],
        "type": tx_type,
        "amount": float(amount),
        "description": description,
        "project_name": project_name,
        "created_at": datetime.now().isoformat()
    }
    transactions.append(transaction)
    _save_json(TRANSACTIONS_FILE, transactions)
    
    msg = f"[成功] 已记录{tx_type}：{amount}万"
    if description:
        msg += f"\n说明：{description}"
    if project_name:
        msg += f"\n项目：{project_name}"
    return msg


def list_transactions(project_name=None, tx_type=None):
    """列出收支记录"""
    transactions = _load_json(TRANSACTIONS_FILE)
    
    if project_name:
        transactions = [tx for tx in transactions if tx.get('project_name') == project_name]
    if tx_type:
        transactions = [tx for tx in transactions if tx.get('type') == tx_type]
    
    if not transactions:
        return "[空] 暂无收支记录"
    
    income = sum(tx['amount'] for tx in transactions if tx['type'] == '收入')
    expense = sum(tx['amount'] for tx in transactions if tx['type'] == '支出')
    
    lines = [
        f"💰 收支记录（{len(transactions)}笔）",
        f"累计收入：{income}万 | 累计支出：{expense}万 | 净收益：{income - expense}万",
        ""
    ]
    for i, tx in enumerate(transactions, 1):
        sign = "📈" if tx['type'] == '收入' else "📉"
        lines.append(f"{i}. {sign} {tx['type']} {tx['amount']}万 - {tx['description']}")
        lines.append(f"   时间：{tx['created_at'][:10]}" + (f" | 项目：{tx['project_name']}" if tx.get('project_name') else ""))
        lines.append("")
    return "\n".join(lines)


def delete_transaction(tx_id):
    """删除收支记录"""
    transactions = _load_json(TRANSACTIONS_FILE)
    new_txs = [tx for tx in transactions if tx['id'] != tx_id]
    if len(new_txs) == len(transactions):
        return f"[错误] 记录ID不存在"
    _save_json(TRANSACTIONS_FILE, new_txs)
    return "[成功] 收支记录已删除"


def stats():
    """项目统计"""
    projects = _load_json(PROJECTS_FILE)
    transactions = _load_json(TRANSACTIONS_FILE)
    tasks = _load_json(TASKS_FILE)
    contracts = _load_json(CONTRACTS_FILE)
    
    if not projects:
        return "[空] 暂无项目数据"
    
    lines = ["📊 项目统计报表", "=" * 40, ""]
    
    total_budget = sum(p['budget'] for p in projects)
    total_income = sum(tx['amount'] for tx in transactions if tx['type'] == '收入')
    total_expense = sum(tx['amount'] for tx in transactions if tx['type'] == '支出')
    completed_projects = len([p for p in projects if p['status'] == '已完成'])
    
    lines.append(f"项目总数：{len(projects)}")
    lines.append(f"已完成项目：{completed_projects}个")
    lines.append(f"任务总数：{len(tasks)}")
    lines.append(f"合同总数：{len(contracts)}份")
    lines.append("")
    lines.append(f"总预算：{total_budget}万")
    lines.append(f"累计收入：{total_income}万")
    lines.append(f"累计支出：{total_expense}万")
    lines.append(f"当前利润：{total_income - total_expense}万")
    lines.append("")
    lines.append("-" * 40)
    lines.append("各项目明细：")
    lines.append("")
    
    for p in projects:
        proj_txs = [tx for tx in transactions if tx.get('project_name') == p['name']]
        proj_income = sum(tx['amount'] for tx in proj_txs if tx['type'] == '收入')
        proj_expense = sum(tx['amount'] for tx in proj_txs if tx['type'] == '支出')
        proj_tasks = [t for t in tasks if t.get('project_name') == p['name']]
        proj_contracts = [c for c in contracts if c.get('project_name') == p['name']]
        
        lines.append(f"【{p['name']}】")
        lines.append(f"  状态：{p['status']} | 预算：{p['budget']}万")
        lines.append(f"  收入：{proj_income}万 | 支出：{proj_expense}万 | 利润：{proj_income - proj_expense}万")
        lines.append(f"  任务：{len(proj_tasks)}个 | 合同：{len(proj_contracts)}份")
        lines.append("")
    
    return "\n".join(lines)


# ==================== 统一入口 ====================

def handle(query: str) -> str:
    """
    统一入口函数，解析中文指令并路由
    """
    query = query.strip()
    
    # 项目管理
    if query in ["项目列表", "查看项目"]:
        return list_projects()
    
    if query.startswith("创建项目：") or query.startswith("新建项目："):
        # 格式：创建项目：xxx，类别=xxx，预算=xxx
        parts = query.split("：")[1] if "：" in query else query.split("：")[1]
        name = parts.split("，")[0].strip()
        category = "建筑工程"
        budget = 0
        for part in parts.split("，")[1:]:
            if "类别" in part:
                category = part.split("=")[-1].strip()
            if "预算" in part:
                budget = float(part.split("=")[-1].strip().replace("万", ""))
        return create_project(name, category, budget)
    
    if query.startswith("项目详情：") or query.startswith("查看项目："):
        name = query.split("：")[1].strip()
        return get_project(name)
    
    if query.startswith("更新项目：") or query.startswith("修改项目："):
        parts = query.split("：")[1]
        name = parts.split("，")[0].strip()
        fields = {}
        for part in parts.split("，")[1:]:
            if "=" in part:
                key, value = part.split("=", 1)
                key = key.strip()
                value = value.strip()
                if key == "状态":
                    fields['status'] = value
                elif key == "预算":
                    fields['budget'] = float(value.replace("万", ""))
        if fields:
            return update_project(name, **fields)
        return "[错误] 请提供要更新的字段，格式：更新项目：xxx，状态=已完成"
    
    if query.startswith("删除项目："):
        name = query.split("：")[1].strip()
        return delete_project(name)
    
    # 任务管理
    if query in ["任务列表", "查看任务"]:
        return list_tasks()
    
    if query.startswith("任务列表：") or query.startswith("项目任务："):
        name = query.split("：")[1].strip()
        return list_tasks(project_name=name)
    
    if query.startswith("创建任务：") or query.startswith("新建任务："):
        parts = query.split("：")[1]
        title = parts.split("，")[0].strip()
        project_name = None
        priority = "中"
        for part in parts.split("，")[1:]:
            if "所属项目" in part or "项目" in part:
                project_name = part.split("=")[-1].strip()
            if "优先级" in part or "优先" in part:
                priority = part.split("=")[-1].strip()
        return create_task(title, project_name, priority)
    
    if query.startswith("完成任务："):
        task_id = query.split("：")[1].strip()
        return update_task(task_id, status="已完成")
    
    if query.startswith("删除任务："):
        task_id = query.split("：")[1].strip()
        return delete_task(task_id)
    
    # 合同管理
    if query in ["合同列表", "查看合同"]:
        return list_contracts()
    
    if query.startswith("录入合同：") or query.startswith("新建合同："):
        # 格式：录入合同：xxx，甲方=xxx，乙方=xxx，金额=xxx，类型=xxx
        parts = query.split("：")[1]
        name = parts.split("，")[0].strip()
        party_a, party_b, amount, project_name, contract_type = "", "", 0, None, "采购合同"
        for part in parts.split("，")[1:]:
            if "甲方" in part:
                party_a = part.split("=")[-1].strip()
            if "乙方" in part:
                party_b = part.split("=")[-1].strip()
            if "金额" in part:
                amount = float(part.split("=")[-1].strip().replace("万", ""))
            if "类型" in part:
                contract_type = part.split("=")[-1].strip()
            if "项目" in part and "类型" not in part:
                project_name = part.split("=")[-1].strip()
        if not party_a or not party_b:
            return "[错误] 请提供甲方和乙方信息"
        return create_contract(name, party_a, party_b, amount, project_name, contract_type)
    
    if query.startswith("删除合同："):
        contract_id = query.split("：")[1].strip()
        return delete_contract(contract_id)
    
    # 收支管理
    if query in ["收支列表", "查看收支"]:
        return list_transactions()
    
    if query.startswith("记一笔收入：") or query.startswith("记录收入："):
        parts = query.split("：")[1]
        amount = float(parts.split("，")[0].strip().replace("万", ""))
        description = ""
        project_name = None
        for part in parts.split("，")[1:]:
            if "描述" in part or "说明" in part:
                description = part.split("=")[-1].strip()
            if "项目" in part:
                project_name = part.split("=")[-1].strip()
        return create_transaction("收入", amount, description, project_name)
    
    if query.startswith("记一笔支出：") or query.startswith("记录支出："):
        parts = query.split("：")[1]
        amount = float(parts.split("，")[0].strip().replace("万", ""))
        description = ""
        project_name = None
        for part in parts.split("，")[1:]:
            if "描述" in part or "说明" in part:
                description = part.split("=")[-1].strip()
            if "项目" in part:
                project_name = part.split("=")[-1].strip()
        return create_transaction("支出", amount, description, project_name)
    
    if query in ["项目统计", "统计数据", "统计报表"]:
        return stats()
    
    # 默认回复
    return f"""[帮助] 工程管理技能支持以下操作：

📋 项目管理：
- 项目列表
- 创建项目：xxx，类别=xxx，预算=xxx
- 项目详情：xxx
- 更新项目：xxx，状态=已完成

📝 任务管理：
- 任务列表
- 任务列表：xxx（某项目的任务）
- 创建任务：xxx，所属项目=xxx，优先级=高

📜 合同管理：
- 合同列表
- 录入合同：xxx，甲方=xxx，乙方=xxx，金额=xxx

💰 收支管理：
- 收支列表
- 记一笔收入：100万，描述=xxx，项目=xxx
- 记一笔支出：50万，描述=xxx
- 项目统计
"""


if __name__ == "__main__":
    # 测试
    print(handle("项目列表"))
    print(handle("创建项目：深圳地铁12号线，类别=市政工程，预算=3500"))
    print(handle("项目列表"))
