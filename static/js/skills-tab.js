// ─── 技能独立 Tab 逻辑（带分类和搜索）─────────────────────────────

// 技能分类映射
const SKILL_CATEGORIES = {
  "工程管理": {
    icon: "🏗️",
    keywords: ["project-mgmt", "senior-project-manager", "project-activation-manager", "pre-sales-engineer", "solution-strategist", "government-digital-pre-sales"]
  },
  "测试与质量": {
    icon: "🧪",
    keywords: ["test-api-test-engineer", "test-embedded-quality-engineer", "test-tool-evaluator"]
  },
  "工程技术": {
    icon: "⚙️",
    keywords: ["engineering-security-engineer", "engineering-self-optimizing-architect", "engineering-solidity-smart-contract-engineer", "engineering-technical-writer", "engineering-threat-detection-engineer"]
  },
  "内容与运营": {
    icon: "📢",
    keywords: ["content-creator", "social-media-strategist", "douyin-strategist", "xiaohongshu-operator", "wechat-gzh-operator", "read-gzh", "private-domain-operator"]
  },
  "金融与分析": {
    icon: "📊",
    keywords: ["financial-forecaster", "financial-tracker", "accounts-payable-specialist", "pricing-optimizer", "risk-evaluator"]
  },
  "法律与合规": {
    icon: "⚖️",
    keywords: ["legal-contract-reviewer", "compliance-auditor", "blockchain-security-auditor"]
  },
  "客服与沟通": {
    icon: "💬",
    keywords: ["customer-service-responder", "im-integration"]
  },
  "工具与基础": {
    icon: "🔧",
    keywords: ["web-search", "screenshot", "diary", "create-skill", "skill-evolve", "infrastructure-maintainer"]
  }
};

function getSkillCategory(skillName) {
  const lower = skillName.toLowerCase();
  for (const [cat, info] of Object.entries(SKILL_CATEGORIES)) {
    if (info.keywords.some(k => lower.includes(k))) {
      return { name: cat, icon: info.icon };
    }
  }
  return { name: "其他", icon: "📌" };
}

function renderSkillsTab(skills) {
  const list = document.getElementById("skill-list");
  if (!skills || skills.length === 0) {
    list.innerHTML = '<div style="font-size:12px;color:#6b7280;text-align:center;padding:12px 0">暂无技能<br><span style="font-size:10px">在 skills/ 目录下创建技能文件夹</span></div>';
    return;
  }

  // 按分类分组
  const groups = {};
  skills.forEach(s => {
    const cat = getSkillCategory(s.name);
    if (!groups[cat.name]) groups[cat.name] = { icon: cat.icon, skills: [] };
    groups[cat.name].skills.push(s);
  });

  // 按分类渲染
  let html = "";
  for (const [catName, catData] of Object.entries(groups)) {
    html += `
      <div class="skill-category" style="margin-bottom:12px">
        <div style="font-size:11px;font-weight:600;color:#6b7280;margin-bottom:4px;padding-left:2px">
          ${catData.icon} ${catName} <span style="color:#374151">(${catData.skills.length})</span>
        </div>
        ${catData.skills.map(s => `
          <div class="skill-card" data-name="${escHtml(s.name)}" title="点击查看详情" style="cursor:pointer;background:#1e2230;border:1px solid #2d3340;border-radius:6px;padding:7px 10px;margin-bottom:3px;transition:border-color .15s">
            <div style="display:flex;align-items:center;justify-content:space-between">
              <span style="font-size:12px;color:#e5e7eb;font-weight:500">${escHtml(s.name)}</span>
              <span style="font-size:10px;background:#1d4ed8;color:#bfdbfe;padding:1px 6px;border-radius:3px;flex-shrink:0;margin-left:6px">已加载</span>
            </div>
            ${s.description ? `<div style="font-size:11px;color:#6b7280;margin-top:3px;overflow:hidden;white-space:nowrap;text-overflow:ellipsis">${escHtml(s.description)}</div>` : ''}
          </div>
        `).join("")}
      </div>`;
  }

  list.innerHTML = html;

  // 绑定点击事件
  list.querySelectorAll(".skill-card").forEach(card => {
    card.addEventListener("mouseenter", () => card.style.borderColor = "#4b5563");
    card.addEventListener("mouseleave", () => card.style.borderColor = "#2d3340");
    card.addEventListener("click", async () => {
      const name = card.dataset.name;
      try {
        const res = await fetch(`/skills/${encodeURIComponent(name)}`);
        const { content } = await res.json();
        showSkillPreview(name, content);
      } catch (e) {
        alert("获取技能详情失败: " + e.message);
      }
    });
  });

  // 存储所有技能数据供搜索
  list._allSkills = skills;
}

// 搜索过滤
const skillSearchInput = document.getElementById("skill-search");
if (skillSearchInput) {
  skillSearchInput.addEventListener("input", function() {
    const q = this.value.toLowerCase().trim();
    const list = document.getElementById("skill-list");
    if (!list._allSkills) return;
    if (!q) {
      renderSkillsTab(list._allSkills);
      return;
    }
    const filtered = list._allSkills.filter(s =>
      s.name.toLowerCase().includes(q) ||
      (s.description || "").toLowerCase().includes(q)
    );
    renderSkillsTab(filtered);
    list._allSkills = list._allSkills; // 保留原始数据
  });
}

// 加载技能并渲染到独立Tab
async function loadSkillsTab() {
  try {
    const res = await fetch("/skills");
    const { skills } = await res.json();
    renderSkillsTab(skills);
    // 同时保持原settings中的技能面板也能用
    if (typeof renderSkills === "function") renderSkills(skills);
  } catch {
    const list = document.getElementById("skill-list");
    if (list) list.innerHTML = '<div style="font-size:12px;color:#ef4444">无法获取技能状态</div>';
  }
}

// Tab 切换时加载
document.addEventListener("DOMContentLoaded", () => {
  // Tab 切换逻辑扩展（支持skills tab）
  const tabBtns = document.querySelectorAll(".tab-btn");
  tabBtns.forEach(btn => {
    btn.addEventListener("click", () => {
      const tabName = btn.dataset.tab;
      // 切换按钮状态
      tabBtns.forEach(b => b.classList.remove("active"));
      btn.classList.add("active");
      // 切换面板
      document.querySelectorAll(".tab-panel").forEach(panel => {
        panel.style.display = "none";
      });
      const panel = document.getElementById(`tab-${tabName}`);
      if (panel) {
        panel.style.display = tabName === "settings" ? "block" : "flex";
        panel.style.flexDirection = "column";
      }
      // 切到技能Tab时加载
      if (tabName === "skills") {
        loadSkillsTab();
      }
    });
  });

  // 页面加载时预加载技能数据
  loadSkillsTab();
});
