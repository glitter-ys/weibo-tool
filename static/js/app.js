// ==================== 全局状态 ====================
let currentJobId = null;
let statusTimer = null;
let allResults = [];
let contentTypes = [];
let llmProviders = {};
let llmDefaultProvider = "glm";

const REGIONS = ["北京", "天津", "河北"];
const ACCOUNT_TYPES = ["综合发布", "应急", "气象", "交通", "区县"];
const DEFAULT_CONTENT_TYPES = [
    "预警提醒", "灾情通报", "交通/运行信息",
    "救援救助", "民生服务", "灾后恢复/辟谣",
];

// ==================== 初始化 ====================
document.addEventListener("DOMContentLoaded", async function () {
    // 设置默认日期范围（最近7天）
    const today = new Date();
    const weekAgo = new Date(today);
    weekAgo.setDate(weekAgo.getDate() - 7);

    document.getElementById("end-date").value = formatDate(today);
    document.getElementById("start-date").value = formatDate(weekAgo);

    // 恢复Cookie
    const savedCookie = sessionStorage.getItem("weibo_cookie");
    if (savedCookie) {
        document.getElementById("cookie-input").value = savedCookie;
        updateCookieStatus(true);
    }

    // 加载服务端配置（含LLM提供商列表）
    try {
        const resp = await fetch("/api/config");
        const cfg = await resp.json();
        if (cfg.llm_providers) {
            llmProviders = cfg.llm_providers;
            llmDefaultProvider = cfg.llm_default_provider || "glm";
        }
    } catch (e) {
        console.error("加载配置失败:", e);
    }

    // 初始化提供商下拉
    initProviderSelect();

    // 恢复分类模式
    const savedMode = sessionStorage.getItem("classify_mode");
    if (savedMode === "llm") {
        document.querySelector('input[name="classify-mode"][value="llm"]').checked = true;
        document.getElementById("llm-key-section").style.display = "block";
    }

    // 恢复提供商选择
    const savedProvider = sessionStorage.getItem("llm_provider");
    if (savedProvider && llmProviders[savedProvider]) {
        document.getElementById("llm-provider").value = savedProvider;
    }
    onProviderChange();

    // 恢复 API Key（按提供商）
    const currentProvider = document.getElementById("llm-provider").value;
    const savedKey = sessionStorage.getItem(`llm_key_${currentProvider}`);
    if (savedKey) {
        document.getElementById("llm-key-input").value = savedKey;
    }

    // 恢复并发数
    const savedConcurrency = sessionStorage.getItem("llm_concurrency");
    if (savedConcurrency) {
        document.getElementById("llm-concurrency").value = savedConcurrency;
    }

    // 恢复导出路径
    const savedExportPath = sessionStorage.getItem("export_path");
    if (savedExportPath) {
        document.getElementById("export-path").value = savedExportPath;
    }
    updateExportPreview();

    // 初始化内容类型
    const savedTypes = sessionStorage.getItem("content_types");
    if (savedTypes) {
        try {
            contentTypes = JSON.parse(savedTypes);
        } catch (e) {
            contentTypes = [...DEFAULT_CONTENT_TYPES];
        }
    } else {
        contentTypes = [...DEFAULT_CONTENT_TYPES];
    }
    renderContentTypes();

    // 添加一行默认账号输入
    addAccountRow();
});

function formatDate(date) {
    const y = date.getFullYear();
    const m = String(date.getMonth() + 1).padStart(2, "0");
    const d = String(date.getDate()).padStart(2, "0");
    return `${y}-${m}-${d}`;
}

// ==================== Cookie 管理 ====================
function saveCookie() {
    const cookie = document.getElementById("cookie-input").value.trim();
    if (!cookie) {
        alert("请输入Cookie内容");
        return;
    }
    sessionStorage.setItem("weibo_cookie", cookie);
    updateCookieStatus(true);
    const body = document.getElementById("cookie-body");
    body.style.display = "none";
    document.getElementById("cookie-toggle").classList.add("collapsed");
}

function updateCookieStatus(active) {
    const el = document.getElementById("cookie-status");
    if (active) {
        el.textContent = "已设置";
        el.classList.add("active");
    } else {
        el.textContent = "未设置";
        el.classList.remove("active");
    }
}

function toggleSection(id) {
    const el = document.getElementById(id);
    const toggle = document.getElementById(id.replace("-body", "-toggle"));
    if (el.style.display === "none") {
        el.style.display = "block";
        if (toggle) toggle.classList.remove("collapsed");
    } else {
        el.style.display = "none";
        if (toggle) toggle.classList.add("collapsed");
    }
}

// ==================== LLM 配置 ====================
function initProviderSelect() {
    const select = document.getElementById("llm-provider");
    select.innerHTML = "";
    for (const [key, info] of Object.entries(llmProviders)) {
        const opt = document.createElement("option");
        opt.value = key;
        opt.textContent = info.name;
        if (key === llmDefaultProvider) opt.selected = true;
        select.appendChild(opt);
    }
}

function onClassifyModeChange() {
    const mode = document.querySelector('input[name="classify-mode"]:checked').value;
    document.getElementById("llm-key-section").style.display = mode === "llm" ? "block" : "none";
    sessionStorage.setItem("classify_mode", mode);
}

function onProviderChange() {
    const provider = document.getElementById("llm-provider").value;
    const info = llmProviders[provider];
    if (!info) return;

    // 更新 Key 输入框占位符和提示链接
    const keyInput = document.getElementById("llm-key-input");
    keyInput.placeholder = info.key_placeholder || "";

    const hint = document.getElementById("llm-key-hint");
    hint.innerHTML = `在 <a href="${info.key_link}" target="_blank">${info.key_link_text}</a> 获取 API Key`;

    // 恢复该提供商保存的 key
    const savedKey = sessionStorage.getItem(`llm_key_${provider}`);
    keyInput.value = savedKey || "";

    sessionStorage.setItem("llm_provider", provider);
}

function saveLLMKey() {
    const key = document.getElementById("llm-key-input").value.trim();
    if (!key) {
        alert("请输入 API Key");
        return;
    }
    const provider = document.getElementById("llm-provider").value;
    sessionStorage.setItem(`llm_key_${provider}`, key);
    alert("API Key 已保存");
}

function toggleKeyVisibility() {
    const input = document.getElementById("llm-key-input");
    const btn = input.nextElementSibling;
    if (input.type === "password") {
        input.type = "text";
        btn.textContent = "隐藏";
    } else {
        input.type = "password";
        btn.textContent = "显示";
    }
}

// ==================== 内容类型管理 ====================
function renderContentTypes() {
    const editor = document.getElementById("tag-editor");
    editor.innerHTML = "";
    contentTypes.forEach((type, idx) => {
        const tag = document.createElement("span");
        tag.className = "tag-item";
        tag.innerHTML = `${esc(type)}<button class="tag-remove" onclick="removeContentType(${idx})">&times;</button>`;
        editor.appendChild(tag);
    });
    sessionStorage.setItem("content_types", JSON.stringify(contentTypes));
}

function addContentType() {
    const input = document.getElementById("new-type-input");
    const val = input.value.trim();
    if (!val) return;
    if (contentTypes.includes(val)) {
        alert("该类型已存在");
        return;
    }
    contentTypes.push(val);
    renderContentTypes();
    input.value = "";
}

function removeContentType(idx) {
    if (contentTypes.length <= 1) {
        alert("至少保留一个内容类型");
        return;
    }
    contentTypes.splice(idx, 1);
    renderContentTypes();
}

// ==================== 账号管理 ====================
function addAccountRow(name, region, type) {
    const tbody = document.getElementById("account-tbody");
    const row = document.createElement("tr");

    row.innerHTML = `
        <td><input type="text" class="account-name" placeholder="如：北京发布" value="${name || ""}"></td>
        <td>
            <select class="account-region">
                ${REGIONS.map(r => `<option value="${r}" ${r === region ? "selected" : ""}>${r}</option>`).join("")}
            </select>
        </td>
        <td>
            <select class="account-type">
                ${ACCOUNT_TYPES.map(t => `<option value="${t}" ${t === type ? "selected" : ""}>${t}</option>`).join("")}
            </select>
        </td>
        <td><button class="btn btn-danger btn-small" onclick="removeAccountRow(this)">删除</button></td>
    `;

    tbody.appendChild(row);
}

function removeAccountRow(btn) {
    const tbody = document.getElementById("account-tbody");
    if (tbody.children.length <= 1) {
        alert("至少保留一个账号");
        return;
    }
    btn.closest("tr").remove();
}

function getAccounts() {
    const rows = document.querySelectorAll("#account-tbody tr");
    const accounts = [];
    rows.forEach(row => {
        const name = row.querySelector(".account-name").value.trim();
        const region = row.querySelector(".account-region").value;
        const type = row.querySelector(".account-type").value;
        if (name) {
            accounts.push({ name, region, type });
        }
    });
    return accounts;
}

function toggleBatchInput() {
    const el = document.getElementById("batch-input");
    el.style.display = el.style.display === "none" ? "block" : "none";
}

function importBatch() {
    const text = document.getElementById("batch-textarea").value.trim();
    if (!text) return;

    const lines = text.split("\n");
    document.getElementById("account-tbody").innerHTML = "";

    lines.forEach(line => {
        line = line.trim();
        if (!line) return;
        const parts = line.split(/[,，\t]+/);
        const name = (parts[0] || "").trim();
        const region = (parts[1] || "北京").trim();
        const type = (parts[2] || "综合发布").trim();
        if (name) {
            addAccountRow(name, region, type);
        }
    });

    document.getElementById("batch-input").style.display = "none";
    document.getElementById("batch-textarea").value = "";
}

// ==================== 爬取控制 ====================
async function startScrape() {
    const cookie = sessionStorage.getItem("weibo_cookie");
    if (!cookie) {
        alert("请先设置微博Cookie");
        return;
    }

    const accounts = getAccounts();
    if (accounts.length === 0) {
        alert("请至少添加一个有效账号");
        return;
    }

    const startDate = document.getElementById("start-date").value;
    const endDate = document.getElementById("end-date").value;
    if (!startDate || !endDate) {
        alert("请设置时间范围");
        return;
    }
    if (startDate > endDate) {
        alert("开始日期不能晚于结束日期");
        return;
    }

    // LLM 配置
    const classifyMode = document.querySelector('input[name="classify-mode"]:checked').value;
    const useLLM = classifyMode === "llm";
    const llmProvider = document.getElementById("llm-provider").value;
    const llmApiKey = sessionStorage.getItem(`llm_key_${llmProvider}`) || "";
    const llmConcurrency = parseInt(document.getElementById("llm-concurrency").value) || 3;

    if (useLLM && !llmApiKey) {
        alert("请先保存 API Key");
        return;
    }

    // 保存导出路径
    const exportPath = document.getElementById("export-path").value.trim();
    sessionStorage.setItem("export_path", exportPath);
    sessionStorage.setItem("llm_concurrency", llmConcurrency);

    // 重置状态
    allResults = [];
    document.getElementById("btn-start").style.display = "none";
    document.getElementById("btn-stop").style.display = "inline-block";
    document.getElementById("btn-export").disabled = true;
    document.getElementById("progress-section").style.display = "block";
    document.getElementById("results-section").style.display = "none";
    document.getElementById("error-list").style.display = "none";
    document.getElementById("error-items").innerHTML = "";

    const progressBar = document.getElementById("progress-bar");
    progressBar.style.width = "0%";
    progressBar.classList.add("indeterminate");

    try {
        const resp = await fetch("/api/scrape", {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: JSON.stringify({
                cookie,
                accounts,
                start_date: startDate,
                end_date: endDate,
                use_llm: useLLM,
                llm_provider: llmProvider,
                llm_api_key: llmApiKey,
                llm_concurrency: llmConcurrency,
                content_types: contentTypes,
            }),
        });

        const data = await resp.json();
        if (data.error) {
            alert(data.error);
            resetUI();
            return;
        }

        currentJobId = data.job_id;
        statusTimer = setInterval(pollStatus, 2000);
    } catch (err) {
        alert("请求失败: " + err.message);
        resetUI();
    }
}

async function pollStatus() {
    if (!currentJobId) return;

    try {
        const resp = await fetch(`/api/status/${currentJobId}`);
        const data = await resp.json();

        const progressText = document.getElementById("progress-text");
        const progressBar = document.getElementById("progress-bar");

        if (data.status === "classifying") {
            progressText.textContent = `AI 智能分类中... (共 ${data.total_collected} 条)`;
            progressBar.classList.add("indeterminate");
            progressBar.style.width = "100%";
        } else if (data.search_phase === "locating") {
            progressText.textContent = `正在定位时间范围: ${data.current_account} (${data.account_progress}) - ${data.search_phase_detail || "分析中..."}`;
            progressBar.classList.add("indeterminate");
            progressBar.style.width = "100%";
        } else if (data.current_account) {
            progressText.textContent = `正在采集: ${data.current_account} (${data.account_progress}) - 第${data.current_page}页`;
            if (data.account_progress) {
                const [current, total] = data.account_progress.split("/").map(Number);
                if (total > 0) {
                    const pct = Math.round((current / total) * 100);
                    progressBar.classList.remove("indeterminate");
                    progressBar.style.width = pct + "%";
                }
            }
        }

        document.getElementById("progress-count").textContent = `已采集: ${data.total_collected} 条`;

        // 显示错误
        if (data.errors && data.errors.length > 0) {
            document.getElementById("error-list").style.display = "block";
            const errorItems = document.getElementById("error-items");
            errorItems.innerHTML = data.errors.map(e => `<li>${e}</li>`).join("");
        }

        // 完成
        if (data.status === "completed" || data.status === "stopped") {
            clearInterval(statusTimer);
            statusTimer = null;

            progressBar.classList.remove("indeterminate");
            progressBar.style.width = "100%";
            progressText.textContent = data.status === "completed" ? "采集完成!" : "已停止";

            await loadResults();
            resetUI();
        }
    } catch (err) {
        console.error("轮询状态失败:", err);
    }
}

async function stopScrape() {
    if (!currentJobId) return;
    try {
        await fetch(`/api/stop/${currentJobId}`, { method: "POST" });
    } catch (err) {
        console.error("停止失败:", err);
    }
}

async function loadResults() {
    if (!currentJobId) return;
    try {
        const resp = await fetch(`/api/results/${currentJobId}`);
        const data = await resp.json();
        allResults = data.results || [];
        renderResults(allResults);
        updateTypeFilter();

        if (allResults.length > 0) {
            document.getElementById("results-section").style.display = "block";
            document.getElementById("btn-export").disabled = false;
        }
    } catch (err) {
        console.error("加载结果失败:", err);
    }
}

function resetUI() {
    document.getElementById("btn-start").style.display = "inline-block";
    document.getElementById("btn-stop").style.display = "none";
}

// ==================== 结果展示 ====================
const TYPE_TAG_COLORS = {
    "预警提醒": "tag-warn",
    "灾情通报": "tag-disaster",
    "救援救助": "tag-rescue",
    "交通/运行信息": "tag-traffic",
    "灾后恢复/辟谣": "tag-recovery",
    "民生服务": "tag-service",
    "其他": "tag-other",
};

// 动态颜色列表，用于自定义类型
const EXTRA_TAG_COLORS = ["tag-custom1", "tag-custom2", "tag-custom3", "tag-custom4"];

function getTagClass(type) {
    if (TYPE_TAG_COLORS[type]) return TYPE_TAG_COLORS[type];
    // 为自定义类型分配颜色
    const idx = contentTypes.indexOf(type);
    if (idx >= 0) return EXTRA_TAG_COLORS[idx % EXTRA_TAG_COLORS.length];
    return "tag-other";
}

function updateTypeFilter() {
    const select = document.getElementById("filter-type");
    // 提取实际出现的类型
    const types = new Set(allResults.map(r => r.content_type));
    select.innerHTML = '<option value="">全部类型</option>';
    types.forEach(type => {
        const opt = document.createElement("option");
        opt.value = type;
        opt.textContent = type;
        select.appendChild(opt);
    });
}

function renderResults(results) {
    const tbody = document.getElementById("results-tbody");
    tbody.innerHTML = "";

    document.getElementById("result-count").textContent = `(共 ${results.length} 条)`;

    results.forEach((post, idx) => {
        const tagClass = getTagClass(post.content_type);
        const row = document.createElement("tr");
        row.innerHTML = `
            <td>${idx + 1}</td>
            <td>${esc(post.region)}</td>
            <td>${esc(post.account_name)}</td>
            <td>${esc(post.account_type)}</td>
            <td style="white-space:nowrap">${esc(post.publish_time)}</td>
            <td class="content-cell" title="${esc(post.content)}">${esc(post.content)}</td>
            <td>${post.is_original ? "是" : "否"}</td>
            <td>${post.is_repost ? "是" : "否"}</td>
            <td>${esc(post.repost_source)}</td>
            <td>${post.has_topic ? "是" : "否"}</td>
            <td>${esc(post.topic_names)}</td>
            <td>${post.has_mention ? "是" : "否"}</td>
            <td>${esc(post.mention_targets)}</td>
            <td>${post.like_count}</td>
            <td>${post.comment_count}</td>
            <td>${post.repost_count}</td>
            <td><span class="tag ${tagClass}">${esc(post.content_type)}</span></td>
        `;
        tbody.appendChild(row);
    });
}

function esc(str) {
    if (str == null) return "";
    return String(str)
        .replace(/&/g, "&amp;")
        .replace(/</g, "&lt;")
        .replace(/>/g, "&gt;")
        .replace(/"/g, "&quot;");
}

function filterResults() {
    const typeFilter = document.getElementById("filter-type").value;
    const regionFilter = document.getElementById("filter-region").value;

    let filtered = allResults;
    if (typeFilter) {
        filtered = filtered.filter(r => r.content_type === typeFilter);
    }
    if (regionFilter) {
        filtered = filtered.filter(r => r.region === regionFilter);
    }
    renderResults(filtered);
}

// ==================== Excel 导出 ====================
function updateExportPreview() {
    const exportPath = document.getElementById("export-path").value.trim();
    const preview = document.getElementById("export-preview");
    if (exportPath) {
        const sep = exportPath.includes("\\") ? "\\" : "/";
        const normalized = exportPath.endsWith(sep) ? exportPath : exportPath + sep;
        preview.textContent = `预览路径：${normalized}weibo_data_YYYYMMDD_HHMMSS.xlsx`;
        preview.style.color = "#1DA1F2";
    } else {
        preview.textContent = "当前导出路径：默认目录";
        preview.style.color = "#888";
    }
    sessionStorage.setItem("export_path", exportPath);
}

function exportExcel() {
    if (!currentJobId) return;
    const exportPath = document.getElementById("export-path").value.trim();
    let url = `/api/export/${currentJobId}`;
    if (exportPath) {
        url += `?output_dir=${encodeURIComponent(exportPath)}`;
    }
    window.open(url, "_blank");
}
