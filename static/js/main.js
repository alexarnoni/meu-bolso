"use strict";

// Lightweight logger with levels; default 'warn'. Enable debug via ?debug=1 or localStorage.logLevel
const LOG = (() => {
    const levels = { debug: 10, info: 20, warn: 30, error: 40, none: 50 };
    let level = levels.warn;
    try {
        const sp = new URLSearchParams(location.search);
        const qd = sp.get('debug');
        const stored = localStorage.getItem('logLevel');
        if ((qd && qd !== '0') || (stored && levels[stored] !== undefined)) {
            level = levels[stored || 'debug'];
        }
    } catch { }
    const make = (min, fn) => (...args) => { try { if (level <= min) fn.apply(console, args); } catch { } };
    return {
        setLevel: (name) => { if (levels[name] !== undefined) level = levels[name]; },
        debug: make(levels.debug, console.debug || console.log),
        info: make(levels.info, console.info || console.log),
        warn: make(levels.warn, console.warn || console.log),
        error: make(levels.error, console.error || console.log),
    };
})();

// ===== HELPER FUNCTIONS =====
const STATE = { contas: [] };
function hidePanel(el) {
    if (!el) return;
    el.classList.remove("active");
    el.classList.add("hidden");
    el.setAttribute("aria-hidden", "true");
    el.style.display = "none";
}

function showPanel(el) {
    if (!el) return;
    el.classList.add("active");
    el.classList.remove("hidden");
    el.removeAttribute("aria-hidden");
    el.style.display = "";
}

function applyTheme(t) {
    const r = document.documentElement;
    if (t === "dark") r.classList.add("dark"); else r.classList.remove("dark");
    try { localStorage.setItem("theme", t); } catch { }
}

// Apply saved or preferred theme as early as possible (runs before DOMContentLoaded)
(() => {
    try {
        const saved = localStorage.getItem("theme");
        const prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
        const initial = saved || (prefersDark ? 'dark' : 'light');
        if (initial === 'dark') document.documentElement.classList.add('dark');
        else document.documentElement.classList.remove('dark');
    } catch { }
})();

function getCSRFToken() {
    return sessionStorage.getItem("csrf_token") || "";
}

async function fetchWithCSRF(url, options = {}) {
    const token = getCSRFToken();
    LOG.debug('🔒 CSRF Token:', token ? `${token.substring(0, 10)}...` : 'AUSENTE');

    const defaults = {
        headers: { "Content-Type": "application/json", "X-CSRF-Token": token }
    };
    const merged = { ...defaults, ...options, headers: { ...defaults.headers, ...options.headers } };

    LOG.debug('📤 Request:', options.method || 'GET', url, 'Headers:', merged.headers);

    const response = await fetch(url, merged);
    if (!response.ok) {
        let message = '';
        try {
            const asJson = await response.json();
            message = asJson.error || asJson.message || '';
        } catch {
            try {
                const asText = await response.text();
                // Tenta extrair primeira linha útil do HTML/texto
                message = (asText || '').replace(/<[^>]*>/g, ' ').replace(/\s+/g, ' ').trim().slice(0, 160);
            } catch {
                message = '';
            }
        }
        const finalMsg = message || `HTTP ${response.status}`;
        LOG.error('❌ Response error:', finalMsg);
        throw new Error(finalMsg);
    }
    // Sucesso: decidir pelo Content-Type
    const ct = (response.headers.get('content-type') || '').toLowerCase();
    if (ct.includes('application/json')) {
        return response.json();
    }
    // Para HTML/text (ex.: redirects que retornam página de login), devolve objeto simples
    const text = await response.text().catch(() => '');
    return { ok: true, status: response.status, text };

}

function formatCurrency(value) {
    return new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(value);
}

function cardModerno(label, value, emoji, gradientHint) {
    // Gera gradiente inline para não depender do build do Tailwind
    const gradient = (() => {
        const h = (gradientHint || '').toLowerCase();
        if (h.includes('green')) return 'linear-gradient(135deg, #16a34a, #059669)';
        if (h.includes('emerald')) return 'linear-gradient(135deg, #10b981, #059669)';
        if (h.includes('rose') || h.includes('red')) return 'linear-gradient(135deg, #f43f5e, #ef4444)';
        if (h.includes('purple') || h.includes('indigo')) return 'linear-gradient(135deg, #7c3aed, #4f46e5)';
        if (h.includes('blue') && h.includes('cyan')) return 'linear-gradient(135deg, #3b82f6, #06b6d4)';
        if (h.includes('orange')) return 'linear-gradient(135deg, #f97316, #ef4444)';
        // fallback agradável (azul)
        return 'linear-gradient(135deg, #2563eb, #0891b2)';
    })();

    return `
        <div class="relative overflow-hidden rounded-xl shadow-lg" style="background:${gradient}; background-color:#1f2937;">
            <div class="relative p-6">
                <div class="flex items-center justify-between mb-2">
                    <p class="text-sm font-medium text-white/90">${label}</p>
                    <span class="text-2xl text-white">${emoji}</span>
                </div>
                <p class="text-3xl font-bold text-white drop-shadow">${formatCurrency(value)}</p>
            </div>
        </div>
    `;
}

function renderContasTableModerna(contas) {
    if (!contas || contas.length === 0) {
        return `
            <div class="text-center py-12">
                <p class="text-6xl mb-4">🏦</p>
                <p class="text-slate-600 dark:text-slate-400 mb-4">Nenhuma conta cadastrada</p>
                <button data-btn-primeira-conta class="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors">
                    + Adicionar Primeira Conta
                </button>
            </div>
        `;
    }

    // Renderizar contas em grid compacto
    const contasHtml = contas.map(conta => {
        const inicial = conta.nome.charAt(0).toUpperCase();
        const saldoColor = conta.saldo >= 0 ? "text-green-700 dark:text-green-400" : "text-red-700 dark:text-red-400";
        const corConta = conta.cor || '#3B82F6';

        return `
            <div class="relative overflow-hidden rounded-lg bg-slate-50 dark:bg-slate-800 border-2 border-slate-300 dark:border-slate-700 hover:border-blue-500 dark:hover:border-blue-400 transition-all shadow-sm">
                <div class="absolute top-0 left-0 w-full h-1" style="background: ${corConta};"></div>
                <div class="p-4">
                    <div class="flex items-center gap-2 mb-2">
                        <div class="w-8 h-8 rounded-full flex items-center justify-center text-white font-bold text-sm" style="background: ${corConta};">
                            ${inicial}
                        </div>
                        <div class="flex-1 min-w-0">
                            <p class="font-semibold text-slate-900 dark:text-white text-sm truncate">${conta.nome}</p>
                            <p class="text-xs text-slate-600 dark:text-slate-400">${conta.tipo || 'Corrente'}</p>
                        </div>
                    </div>
                    <p class="font-bold ${saldoColor} text-lg">${formatCurrency(conta.saldo)}</p>
                </div>
            </div>
        `;
    }).join('');

    return `<div class="grid grid-cols-2 md:grid-cols-4 gap-4">${contasHtml}</div>`;
}

// ===== DATA LOADING =====
async function loadPlanInfo() {
    try {
        const data = await fetch('/api/user/plan').then(r => r.json());
        return data;
    } catch (e) {
        LOG.warn('Erro ao carregar info do plano:', e);
        return null;
    }
}

async function loadResumo() {
    const container = document.getElementById("resumo-content");
    if (!container) return;

    container.innerHTML = '<div class="flex justify-center items-center h-64"><div class="animate-spin rounded-full h-16 w-16 border-b-4 border-blue-600"></div></div>';

    try {
        // Carregar info do plano
        const planInfo = await loadPlanInfo();

        const now = new Date();
        const mes = now.getMonth() + 1;
        const ano = now.getFullYear();
        const data = await fetch(`/api/resumo?mes=${mes}&ano=${ano}`).then(r => r.json());

        // Backend retorna: { receitas, despesas, economia, saldo, contas }
        const receitas = Number(data.receitas ?? 0);
        const despesas = Number(data.despesas ?? 0);
        const economia = Number(data.economia ?? (receitas - despesas));
        const saldo = Number(data.saldo ?? 0);

        const economiaGradient = economia >= 0 ? "from-blue-500 to-cyan-600" : "from-orange-500 to-red-600";

        // Card do plano
        let planCard = '';
        if (planInfo) {
            const isPro = planInfo.plan === 'pro';
            const planName = isPro ? '💎 PRO' : '🆓 FREE';
            const planColor = isPro ? 'from-yellow-500 to-amber-600' : 'from-slate-500 to-slate-600';

            let statusMsg = '';
            if (planInfo.is_trial && planInfo.expires_at) {
                const daysLeft = Math.ceil((new Date(planInfo.expires_at) - new Date()) / (1000 * 60 * 60 * 24));
                statusMsg = `<p class="text-xs text-slate-600 dark:text-slate-400 mt-1">Trial: ${daysLeft} dias restantes</p>`;
            }

            // Progresso de uso (transações do mês)
            let usageBar = '';
            if (!isPro && planInfo.limits.transacoes_mes_max) {
                const current = planInfo.usage.transacoes_mes || 0;
                const max = planInfo.limits.transacoes_mes_max;
                const percent = Math.min((current / max) * 100, 100);
                const barColor = percent > 80 ? 'bg-red-500' : percent > 60 ? 'bg-yellow-500' : 'bg-green-500';

                usageBar = `
                    <div class="mt-3">
                        <div class="flex justify-between text-xs text-slate-600 dark:text-slate-400 mb-1">
                            <span>Transações este mês</span>
                            <span>${current}/${max}</span>
                        </div>
                        <div class="w-full bg-slate-200 dark:bg-slate-700 rounded-full h-2">
                            <div class="${barColor} h-2 rounded-full transition-all" style="width: ${percent}%"></div>
                        </div>
                    </div>
                `;
            }

            planCard = `
                <div class="bg-gradient-to-r ${planColor} rounded-xl p-6 text-white shadow-lg">
                    <div class="flex items-center justify-between">
                        <div class="flex-1">
                            <div class="flex items-center gap-2 mb-1">
                                <h3 class="text-xl font-bold">${planName}</h3>
                                ${isPro ? '<span class="text-xs bg-white/20 px-2 py-1 rounded">Ilimitado</span>' : ''}
                            </div>
                            ${statusMsg}
                            ${usageBar}
                        </div>
                        ${!isPro ? '<button onclick="upgradeToPro()" class="px-4 py-2 bg-white text-slate-800 rounded-lg font-medium hover:bg-slate-100 transition-colors text-sm whitespace-nowrap ml-4">Upgrade →</button>' : ''}
                    </div>
                </div>
            `;
        }

        const cards = `
            ${planCard}
            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 my-6">
                ${cardModerno("Receitas", receitas, "💰", "from-green-600 to-emerald-600")}
                ${cardModerno("Despesas", despesas, "💸", "from-rose-600 to-red-600")}
                ${cardModerno("Economia", economia, "📊", economiaGradient)}
                ${cardModerno("Saldo Total", saldo, "💎", "from-purple-600 to-indigo-600")}
            </div>
        `;

        STATE.contas = (data.contas || []).map(c => ({
            ...c,
            saldo: typeof c.saldo_atual === 'number' ? c.saldo_atual : Number(c.saldo_atual || 0)
        }));
        const contasHtml = renderContasTableModerna(STATE.contas);

        // Top categorias do mês (usa mesmo endpoint dos relatórios)
        let categoriasHtml = '<div class="text-slate-600 dark:text-slate-400">Sem dados de categorias.</div>';
        try {
            const now2 = new Date();
            const mes2 = now2.getMonth() + 1;
            const ano2 = now2.getFullYear();
            const categorias = await fetch(`/api/graficos/categorias?mes=${mes2}&ano=${ano2}`).then(r => r.json());
            if (categorias && Array.isArray(categorias.labels) && Array.isArray(categorias.values)) {
                const pares = categorias.labels.map((label, i) => ({ label, value: categorias.values[i] || 0 }))
                    .sort((a, b) => b.value - a.value)
                    .slice(0, 5);
                categoriasHtml = `
                    <ul class="divide-y divide-slate-200 dark:divide-slate-700">
                        ${pares.map(p => `
                            <li class="flex items-center justify-between py-2">
                                <span class="text-slate-700 dark:text-slate-300">${p.label}</span>
                                <span class="font-semibold text-slate-900 dark:text-white">${formatCurrency(Number(p.value || 0))}</span>
                            </li>
                        `).join('')}
                    </ul>
                `;
            }
        } catch { }

        // Ações rápidas e mini tendência
        const quickActions = `
            <div class="flex items-center justify-between mb-4">
                <div class="flex gap-2">
                    <button data-qa="receita" class="px-3 py-2 bg-emerald-600 hover:bg-emerald-700 text-white rounded-lg text-sm">+ Receita</button>
                    <button data-qa="despesa" class="px-3 py-2 bg-rose-600 hover:bg-rose-700 text-white rounded-lg text-sm">+ Despesa</button>
                </div>
                <div class="hidden md:flex items-center gap-3 text-slate-600 dark:text-slate-300 text-sm">
                    <span>📉 Tendência 12 meses</span>
                </div>
            </div>`;

        const miniTrend = `<div class="w-full mb-6"><canvas id="mini-trend" height="60"></canvas></div>`;

        container.innerHTML = `
            ${quickActions}
            ${miniTrend}
            ${cards}
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div class="bg-slate-50 dark:bg-slate-800 rounded-xl shadow-lg border border-slate-300 dark:border-slate-700 p-8">
                    <h3 class="text-xl font-bold text-slate-900 dark:text-white mb-6 flex items-center gap-2">
                        <span>🏦</span> Minhas Contas
                    </h3>
                    <div class="space-y-3">
                        ${contasHtml}
                    </div>
                </div>
                <div class="bg-slate-50 dark:bg-slate-800 rounded-xl shadow-lg border border-slate-300 dark:border-slate-700 p-8">
                    <h3 class="text-xl font-bold text-slate-900 dark:text-white mb-6 flex items-center gap-2">
                        <span>🍕</span> Top categorias do mês
                    </h3>
                    ${categoriasHtml}
                </div>
            </div>
        `;

        // carregar mini tendência
        try {
            const mensal = await fetch(`/api/graficos/mensal?ano=${ano}`).then(r => r.json());
            drawMiniTrend('mini-trend', mensal.labels, mensal.receitas, mensal.despesas);
        } catch { }
    } catch (error) {
        container.innerHTML = `
            <div class="bg-red-50 dark:bg-red-900/20 rounded-xl p-8 text-center">
                <p class="text-6xl mb-4">⚠️</p>
                <p class="text-red-600 dark:text-red-400">${error.message}</p>
            </div>
        `;
    }
}

function drawMiniTrend(canvasId, labels, receitas, despesas) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;
    new Chart(ctx, {
        type: 'line',
        data: {
            labels,
            datasets: [
                { label: 'Receitas', data: receitas, borderColor: '#10b981', backgroundColor: 'transparent', tension: 0.3, pointRadius: 0, borderWidth: 2 },
                { label: 'Despesas', data: despesas, borderColor: '#ef4444', backgroundColor: 'transparent', tension: 0.3, pointRadius: 0, borderWidth: 2 }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            plugins: { legend: { display: false } },
            scales: {
                x: { display: false },
                y: { display: false }
            },
            elements: { line: { borderJoinStyle: 'round' } }
        }
    });
}

async function loadContas() {
    const container = document.getElementById("contas-content");
    if (!container) return;

    container.innerHTML = '<div class="flex justify-center items-center h-64"><div class="animate-spin rounded-full h-16 w-16 border-b-4 border-blue-600"></div></div>';

    try {
        const contas = await fetch("/api/contas").then(r => r.json());

        // Atualiza STATE.contas para alimentar selects do modal de transação
        try {
            STATE.contas = (contas || []).map(c => ({
                ...c,
                saldo: typeof c.saldo_atual === 'number' ? c.saldo_atual : Number(c.saldo_atual || 0)
            }));
        } catch { }

        if (!contas || contas.length === 0) {
            container.innerHTML = `
                <div class="text-center py-12">
                    <p class="text-6xl mb-4">🏦</p>
                    <p class="text-slate-600 dark:text-slate-400 mb-4">Nenhuma conta cadastrada</p>
                    <button data-btn-primeira-conta class="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors">
                        + Adicionar Primeira Conta
                    </button>
                </div>
            `;
            return;
        }

        // Renderizar lista de contas com ações
        const contasHtml = contas.map(conta => {
            const inicial = conta.nome.charAt(0).toUpperCase();
            const saldoColor = conta.saldo_atual >= 0 ? "text-green-600 dark:text-green-400" : "text-red-600 dark:text-red-400";
            const corConta = conta.cor || '#3B82F6';
            const tipo = conta.tipo_conta === 'cartao' ? 'Cartão de Crédito' : 'Conta Corrente';

            return `
                <div class="flex items-center justify-between p-4 bg-slate-50 dark:bg-slate-800 rounded-lg border-2 border-slate-200 dark:border-slate-700 hover:border-blue-500 dark:hover:border-blue-400 transition-all">
                    <div class="flex items-center gap-3 flex-1">
                        <div class="w-12 h-12 rounded-full flex items-center justify-center text-white font-bold" style="background: ${corConta};">
                            ${inicial}
                        </div>
                        <div class="flex-1">
                            <p class="font-semibold text-slate-900 dark:text-white">${conta.nome}</p>
                            <p class="text-sm text-slate-600 dark:text-slate-400">${tipo}</p>
                        </div>
                    </div>
                    <div class="flex items-center gap-4">
                        <button 
                            class="px-3 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded-lg transition-colors text-sm"
                            title="Nova transação"
                            data-tx-open
                            data-conta-id="${conta.id}"
                            data-conta-tipo="${conta.tipo_conta}">
                            ${conta.tipo_conta === 'cartao' ? '+ Compra' : '+ Transação'}
                        </button>
                        <div class="text-right">
                            <p class="text-xs text-slate-600 dark:text-slate-400 mb-1">Saldo</p>
                            <input 
                                type="number" 
                                step="0.01" 
                                value="${conta.saldo_atual}" 
                                data-conta-id="${conta.id}"
                                data-input-saldo
                                class="w-32 px-2 py-1 text-right font-bold ${saldoColor} bg-white dark:bg-slate-700 border border-slate-300 dark:border-slate-600 rounded focus:outline-none focus:ring-2 focus:ring-blue-500"
                            />
                        </div>
                        <button 
                            data-btn-excluir="${conta.id}"
                            data-conta-nome="${conta.nome}"
                            class="px-3 py-2 bg-red-600 hover:bg-red-700 text-white rounded-lg transition-colors"
                            title="Excluir conta">
                            🗑️
                        </button>
                    </div>
                </div>
            `;
        }).join('');

        // Montar também a seção de transações do mês
        const now = new Date();
        const mes = now.getMonth() + 1;
        const ano = now.getFullYear();
        container.innerHTML = `
            <div class="space-y-3">${contasHtml}</div>
            <div class="mt-8 bg-slate-50 dark:bg-slate-800 rounded-xl border border-slate-300 dark:border-slate-700">
                <div class="p-4 border-b border-slate-300 dark:border-slate-700 flex items-center justify-between">
                    <h3 class="text-lg font-bold text-slate-900 dark:text-white flex items-center gap-2">
                        <span>🧾</span> Transações do mês
                    </h3>
                    <span class="text-sm text-slate-600 dark:text-slate-400">${String(mes).padStart(2, '0')}/${ano}</span>
                </div>
                <div id="contas-transacoes" class="p-4">
                    <div class="flex justify-center items-center h-20"><div class="animate-spin rounded-full h-8 w-8 border-b-4 border-blue-600"></div></div>
                </div>
            </div>
        `;

        // Buscar e renderizar transações do mês
        try {
            const trans = await fetch(`/api/transacoes?mes=${mes}&ano=${ano}`).then(r => r.json());
            const txContainer = document.getElementById('contas-transacoes');
            if (txContainer) txContainer.innerHTML = renderTransacoesList(trans || []);
        } catch (e) {
            const txContainer = document.getElementById('contas-transacoes');
            if (txContainer) txContainer.innerHTML = `<p class="text-red-600 dark:text-red-400">${e.message}</p>`;
        }
    } catch (error) {
        container.innerHTML = `
            <div class="bg-red-50 dark:bg-red-900/20 rounded-xl p-8 text-center">
                <p class="text-6xl mb-4">⚠️</p>
                <p class="text-red-600 dark:text-red-400">${error.message}</p>
            </div>
        `;
    }
}

function renderTransacoesList(transacoes) {
    if (!transacoes || transacoes.length === 0) {
        return `<p class="text-slate-600 dark:text-slate-400">Sem transações registradas neste mês.</p>`;
    }
    return `
        <ul class="divide-y divide-slate-200 dark:divide-slate-700">
            ${transacoes.map(t => {
        const sinal = t.tipo === 'receita' ? '+' : '-';
        const cor = t.tipo === 'receita' ? 'text-emerald-600 dark:text-emerald-400' : 'text-rose-600 dark:text-rose-400';
        const pagoBadge = t.pago ? '<span class="ml-2 text-xs px-2 py-0.5 rounded bg-emerald-100 text-emerald-700 dark:bg-emerald-900/30 dark:text-emerald-300">pago</span>' : '<span class="ml-2 text-xs px-2 py-0.5 rounded bg-amber-100 text-amber-700 dark:bg-amber-900/30 dark:text-amber-300">pendente</span>';
        return `
                    <li class="py-3 flex items-center gap-3">
                        <div class="flex-1 min-w-0">
                            <p class="font-medium text-slate-900 dark:text-white truncate">${t.descricao} ${pagoBadge}</p>
                            <p class="text-sm text-slate-600 dark:text-slate-400 truncate">${t.categoria || ''} · ${t.conta_nome || ''}</p>
                        </div>
                        <div class="text-right">
                            <p class="font-semibold ${cor}">${sinal} ${formatCurrency(Number(t.valor || 0))}</p>
                            <div class="flex gap-2 justify-end mt-2">
                                <button data-tx-toggle="${t.id}" class="px-2 py-1 text-xs border border-slate-300 dark:border-slate-600 rounded hover:bg-slate-50 dark:hover:bg-slate-700">${t.pago ? 'Desmarcar' : 'Marcar pago'}</button>
                                <button data-tx-delete="${t.id}" class="px-2 py-1 text-xs bg-red-600 hover:bg-red-700 text-white rounded">Excluir</button>
                            </div>
                        </div>
                    </li>
                `;
    }).join('')}
        </ul>
    `;
}

// ===== GERENCIAMENTO DE CONTAS =====
async function atualizarSaldoConta(id, novoSaldo) {
    try {
        await fetchWithCSRF(`/api/contas/${id}`, {
            method: 'PUT',
            body: JSON.stringify({ saldo_atual: parseFloat(novoSaldo) })
        });

        // Feedback visual
        const input = document.querySelector(`input[data-conta-id="${id}"]`);
        if (input) {
            input.classList.add('ring-2', 'ring-green-500');
            setTimeout(() => input.classList.remove('ring-2', 'ring-green-500'), 1000);
        }

        // Recarregar resumo se estiver na tab
        const resumoPanel = document.querySelector('[data-tab-panel="resumo"]');
        if (resumoPanel && resumoPanel.classList.contains('active')) {
            loadResumo();
        }
    } catch (error) {
        alert(`Erro ao atualizar saldo: ${error.message}`);
        loadContas(); // Recarregar para restaurar valor original
    }
}

async function excluirConta(id, nome) {
    if (!confirm(`⚠️ Tem certeza que deseja excluir a conta "${nome}"?\n\nTodas as transações vinculadas também serão removidas!`)) {
        return;
    }

    try {
        await fetchWithCSRF(`/api/contas/${id}`, { method: 'DELETE' });
        alert(`✅ Conta "${nome}" excluída com sucesso!`);
        loadContas(); // Recarregar lista

        // Recarregar resumo se estiver na tab
        const resumoPanel = document.querySelector('[data-tab-panel="resumo"]');
        if (resumoPanel && resumoPanel.classList.contains('active')) {
            loadResumo();
        }
    } catch (error) {
        alert(`❌ Erro ao excluir conta: ${error.message}`);
    }
}

function abrirModalNovaConta() {
    const modal = document.getElementById('modal-nova-conta');
    if (modal) {
        modal.classList.remove('hidden');
        document.getElementById('form-nova-conta').reset();
    }
}

function fecharModalNovaConta() {
    const modal = document.getElementById('modal-nova-conta');
    if (modal) {
        modal.classList.add('hidden');
    }
}

// Helper: Show field validation error
function showFieldError(inputElement, message) {
    inputElement.classList.add('input-error');
    const errorMsg = document.createElement('span');
    errorMsg.className = 'error-message';
    errorMsg.textContent = message;
    inputElement.parentElement.appendChild(errorMsg);
}

// Upgrade para plano PRO
async function upgradeToPro() {
    const confirm = window.confirm('🎉 Quer testar o plano PRO grátis por 7 dias?\n\n✅ Contas ilimitadas\n✅ Transações ilimitadas\n✅ Relatórios avançados\n✅ Suporte prioritário');

    if (!confirm) return;

    try {
        await fetchWithCSRF('/api/user/upgrade', {
            method: 'POST',
            body: JSON.stringify({ plan: 'pro', trial: true })
        });

        alert('✅ Plano PRO ativado! Aproveite seus 7 dias grátis!');
        loadResumo(); // Recarregar para mostrar novo plano
    } catch (e) {
        alert(`❌ Erro ao fazer upgrade: ${e.message}`);
    }
}

// Tornar função global para onclick
window.upgradeToPro = upgradeToPro;

async function salvarNovaConta(event) {
    event.preventDefault();

    const form = event.target;

    // Clear previous errors
    form.querySelectorAll('.input-error').forEach(el => el.classList.remove('input-error'));
    form.querySelectorAll('.error-message').forEach(el => el.remove());

    // Validate
    const nome = form.nome.value.trim();
    let hasError = false;

    if (!nome) {
        showFieldError(form.nome, 'Nome é obrigatório');
        hasError = true;
    }

    if (hasError) return;

    const dados = {
        nome: nome,
        tipo_conta: form.tipo_conta.value,
        cor: form.cor.value
    };

    if (dados.tipo_conta === 'corrente') {
        dados.saldo_atual = parseFloat(form.saldo_inicial.value) || 0;
    } else {
        dados.limite_total = parseFloat(form.limite_total.value) || 0;
        dados.dia_fechamento = parseInt(form.dia_fechamento.value) || 10;
        dados.dia_vencimento = parseInt(form.dia_vencimento.value) || 15;
    }

    try {
        await fetchWithCSRF('/api/contas', {
            method: 'POST',
            body: JSON.stringify(dados)
        });

        alert('✅ Conta criada com sucesso!');
        fecharModalNovaConta();
        loadContas();

        // Recarregar resumo se estiver na tab
        const resumoPanel = document.querySelector('[data-tab-panel="resumo"]');
        if (resumoPanel && resumoPanel.classList.contains('active')) {
            loadResumo();
        }
    } catch (error) {
        const msg = error.message || '';
        if (msg.toLowerCase().includes('limite do plano')) {
            const go = confirm(`${msg}\n\nQuer fazer upgrade para o plano PRO e ter acesso ilimitado?`);
            if (go) upgradeToPro();
        } else {
            alert(`❌ Erro ao criar conta: ${msg}`);
        }
    }
}

async function loadRelatorios() {
    const container = document.getElementById("relatorios-content");
    if (!container) return;

    container.innerHTML = '<div class="flex justify-center items-center h-64"><div class="animate-spin rounded-full h-16 w-16 border-b-4 border-blue-600"></div></div>';

    try {
        const now = new Date();
        const mes = now.getMonth() + 1;
        const ano = now.getFullYear();
        const [categorias, mensal] = await Promise.all([
            fetch(`/api/graficos/categorias?mes=${mes}&ano=${ano}`).then(r => r.json()),
            fetch(`/api/graficos/mensal?ano=${ano}`).then(r => r.json())
        ]);

        container.innerHTML = `
            <div class="grid grid-cols-1 lg:grid-cols-2 gap-6">
                <div class="bg-white dark:bg-slate-800 rounded-xl shadow-lg border border-slate-200 dark:border-slate-700 p-6">
                    <h3 class="text-lg font-bold text-slate-900 dark:text-white mb-4 flex items-center gap-2">
                        <span>🍕</span> Gastos por Categoria
                    </h3>
                    <canvas id="pie-chart"></canvas>
                </div>
                <div class="bg-white dark:bg-slate-800 rounded-xl shadow-lg border border-slate-200 dark:border-slate-700 p-6">
                    <h3 class="text-lg font-bold text-slate-900 dark:text-white mb-4 flex items-center gap-2">
                        <span>📈</span> Evolução Mensal
                    </h3>
                    <canvas id="line-chart"></canvas>
                </div>
            </div>
        `;

        drawPieChart("pie-chart", categorias.labels, categorias.values);
        drawLineChart("line-chart", mensal.labels, mensal.receitas, mensal.despesas);
    } catch (error) {
        container.innerHTML = `
            <div class="bg-red-50 dark:bg-red-900/20 rounded-xl p-8 text-center">
                <p class="text-6xl mb-4">⚠️</p>
                <p class="text-red-600 dark:text-red-400">${error.message}</p>
            </div>
        `;
    }
}

function drawPieChart(canvasId, labels, values) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;

    new Chart(ctx, {
        type: "doughnut",
        data: {
            labels: labels,
            datasets: [{
                data: values,
                backgroundColor: [
                    'rgba(255, 99, 132, 0.8)',
                    'rgba(54, 162, 235, 0.8)',
                    'rgba(255, 206, 86, 0.8)',
                    'rgba(75, 192, 192, 0.8)',
                    'rgba(153, 102, 255, 0.8)',
                    'rgba(255, 159, 64, 0.8)'
                ],
                borderWidth: 0
            }]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: { padding: 15 }
                }
            }
        }
    });
}

function drawLineChart(canvasId, labels, receitas, despesas) {
    const ctx = document.getElementById(canvasId);
    if (!ctx) return;

    new Chart(ctx, {
        type: "line",
        data: {
            labels: labels,
            datasets: [
                {
                    label: "Receitas",
                    data: receitas,
                    borderColor: 'rgb(34, 197, 94)',
                    backgroundColor: 'rgba(34, 197, 94, 0.1)',
                    fill: true,
                    tension: 0.4,
                    borderWidth: 3
                },
                {
                    label: "Despesas",
                    data: despesas,
                    borderColor: 'rgb(239, 68, 68)',
                    backgroundColor: 'rgba(239, 68, 68, 0.1)',
                    fill: true,
                    tension: 0.4,
                    borderWidth: 3
                }
            ]
        },
        options: {
            responsive: true,
            maintainAspectRatio: true,
            scales: {
                y: {
                    beginAtZero: true,
                    grid: { color: 'rgba(148, 163, 184, 0.1)' }
                },
                x: {
                    grid: { color: 'rgba(148, 163, 184, 0.1)' }
                }
            },
            plugins: {
                legend: {
                    position: 'bottom',
                    labels: { padding: 15 }
                }
            }
        }
    });
}

// ===== TAB SWITCHING =====
function triggerDataLoad(tabId) {
    switch (tabId) {
        case "resumo": loadResumo(); break;
        case "contas": loadContas(); break;
        case "relatorios": loadRelatorios(); break;
    }
}

// ===== INITIALIZATION =====
document.addEventListener("DOMContentLoaded", async () => {
    // Dynamic current year in footer
    const yearEl = document.getElementById("currentYear");
    if (yearEl) {
        yearEl.textContent = new Date().getFullYear();
    }
    // Theme toggle button
    const themeToggleBtn = document.querySelector("[data-theme-toggle]");
    if (themeToggleBtn) {
        const setLabel = () => {
            const isDark = document.documentElement.classList.contains('dark');
            themeToggleBtn.textContent = isDark ? "🌞 Tema" : "🌙 Tema";
        };
        setLabel();
        themeToggleBtn.addEventListener("click", (e) => {
            const isDark = document.documentElement.classList.contains('dark');
            const next = isDark ? 'light' : 'dark';
            const doToggle = () => { applyTheme(next); };
            if (document.startViewTransition) {
                // Calculate click position as percentage for radial reveal
                const rect = themeToggleBtn.getBoundingClientRect();
                const x = ((rect.left + rect.width / 2) / window.innerWidth) * 100;
                const y = ((rect.top + rect.height / 2) / window.innerHeight) * 100;
                document.documentElement.style.setProperty('--x', `${x}%`);
                document.documentElement.style.setProperty('--y', `${y}%`);
                document.startViewTransition(() => doToggle()).finished.finally(setLabel);
            } else {
                doToggle();
                setLabel();
            }
        });
    }

    // Fetch CSRF token
    try {
        const csrfData = await fetch("/api/csrf").then(r => r.json());
        sessionStorage.setItem("csrf_token", csrfData.csrf_token);
        LOG.info('✅ CSRF token carregado:', csrfData.csrf_token ? `${csrfData.csrf_token.substring(0, 10)}...` : 'VAZIO');
    } catch (error) {
        LOG.error("❌ Erro ao carregar CSRF token:", error);
    }

    // Load user info
    try {
        const userInfo = await fetch("/api/user-info").then(r => r.json());
        const usernameDisplay = document.getElementById("usernameDisplay");
        if (usernameDisplay) {
            usernameDisplay.textContent = userInfo.username || "Usuário";
        }
        // Plan badge in header
        try {
            const badge = document.getElementById('planBadge');
            if (badge) {
                const p = await loadPlanInfo();
                if (p && p.plan) {
                    const isPro = p.plan === 'pro';
                    badge.textContent = isPro ? 'PRO' : 'FREE';
                    badge.title = isPro
                        ? (p.is_trial && p.expires_at ? `PRO (trial até ${new Date(p.expires_at).toLocaleDateString('pt-BR')})` : 'Plano PRO')
                        : 'Plano Free';
                    badge.className = isPro
                        ? 'text-xs px-2 py-1 rounded bg-amber-400 text-slate-900 font-semibold'
                        : 'text-xs px-2 py-1 rounded bg-slate-200 dark:bg-slate-700 text-slate-700 dark:text-slate-200';
                }
            }
        } catch (_) { }
    } catch (error) {
        LOG.error("Erro ao carregar info do usuário:", error);
    }

    // Logout button
    const logoutBtn = document.querySelector("[data-logout]");
    if (logoutBtn) {
        logoutBtn.addEventListener("click", async () => {
            try {
                await fetchWithCSRF("/logout", { method: "POST" });
                window.location.href = "/login";
            } catch (error) {
                LOG.error("Erro ao fazer logout:", error);
                alert("Erro ao sair. Tente novamente.");
            }
        });
    }

    // Setup tab navigation (click + a11y)
    const tabButtons = Array.from(document.querySelectorAll('[data-tab-btn]'));

    function activateTab(tabId) {
        const btn = tabButtons.find(b => b.getAttribute('data-tab-btn') === tabId);
        if (!btn) return;

        // Update buttons visual + aria
        tabButtons.forEach(b => {
            b.classList.remove('border-b-2', 'border-blue-500', 'text-blue-600', 'dark:text-blue-400');
            b.classList.add('border-transparent');
            b.setAttribute('aria-selected', 'false');
            b.setAttribute('tabindex', '-1');
        });
        btn.classList.remove('border-transparent');
        btn.classList.add('border-b-2', 'border-blue-500', 'text-blue-600', 'dark:text-blue-400');
        btn.setAttribute('aria-selected', 'true');
        btn.setAttribute('tabindex', '0');

        // Update panels
        document.querySelectorAll('[data-tab-panel]').forEach(panel => {
            panel.classList.add('hidden');
            panel.classList.remove('active');
            panel.style.display = 'none';
            panel.setAttribute('aria-hidden', 'true');
        });
        const activePanel = document.querySelector(`[data-tab-panel="${tabId}"]`);
        if (activePanel) {
            activePanel.classList.remove('hidden');
            activePanel.classList.add('active');
            activePanel.style.display = '';
            activePanel.removeAttribute('aria-hidden');
        }

        // Load data + persist
        triggerDataLoad(tabId);
        try { localStorage.setItem('activeTab', tabId); } catch { }
    }

    tabButtons.forEach(btn => {
        btn.addEventListener('click', () => {
            const tabId = btn.getAttribute('data-tab-btn');
            if (tabId) activateTab(tabId);
        });
        // Keyboard navigation
        btn.addEventListener('keydown', (e) => {
            const currentIndex = tabButtons.indexOf(btn);
            let targetIndex = currentIndex;
            if (e.key === 'ArrowRight') targetIndex = (currentIndex + 1) % tabButtons.length;
            else if (e.key === 'ArrowLeft') targetIndex = (currentIndex - 1 + tabButtons.length) % tabButtons.length;
            else if (e.key === 'Home') targetIndex = 0;
            else if (e.key === 'End') targetIndex = tabButtons.length - 1;
            else if (e.key === 'Enter' || e.key === ' ') {
                // activate current
                const tabId = btn.getAttribute('data-tab-btn');
                if (tabId) activateTab(tabId);
                return;
            } else {
                return;
            }
            e.preventDefault();
            const targetBtn = tabButtons[targetIndex];
            targetBtn.focus();
            const targetId = targetBtn.getAttribute('data-tab-btn');
            if (targetId) activateTab(targetId);
        });
    });

    // Restore last active tab or default to resumo
    const lastTab = localStorage.getItem('activeTab') || 'resumo';
    activateTab(lastTab);

    // ===== MODAL DE CONTAS - Event Listeners =====
    const btnNovaConta = document.querySelector("[data-btn-nova-conta]");
    if (btnNovaConta) {
        btnNovaConta.addEventListener("click", abrirModalNovaConta);
    }

    const btnFecharModal = document.querySelector("[data-btn-fechar-modal]");
    if (btnFecharModal) {
        btnFecharModal.addEventListener("click", fecharModalNovaConta);
    }

    const btnCancelarModal = document.querySelector("[data-btn-cancelar-modal]");
    if (btnCancelarModal) {
        btnCancelarModal.addEventListener("click", fecharModalNovaConta);
    }

    // Toggle campos do formulário (corrente vs cartão)
    const selectTipoConta = document.getElementById("select-tipo-conta");
    if (selectTipoConta) {
        selectTipoConta.addEventListener("change", (e) => {
            const camposCorrente = document.getElementById('campos-corrente');
            const camposCartao = document.getElementById('campos-cartao');
            if (e.target.value === 'cartao') {
                camposCorrente.classList.add('hidden');
                camposCartao.classList.remove('hidden');
            } else {
                camposCorrente.classList.remove('hidden');
                camposCartao.classList.add('hidden');
            }
        });
    }

    // Submit form nova conta
    const formNovaConta = document.getElementById("form-nova-conta");
    if (formNovaConta) {
        formNovaConta.addEventListener("submit", salvarNovaConta);
    }

    // Event delegation para botões dinâmicos (excluir, saldo)
    document.addEventListener("click", async (e) => {
        // Botão excluir conta
        if (e.target.hasAttribute("data-btn-excluir")) {
            const id = e.target.getAttribute("data-btn-excluir");
            const nome = e.target.getAttribute("data-conta-nome");
            await excluirConta(id, nome);
        }

        // Botão "adicionar primeira conta"
        if (e.target.hasAttribute("data-btn-primeira-conta")) {
            abrirModalNovaConta();
        }

        // Ações rápidas do resumo
        const qa = e.target.getAttribute('data-qa');
        if (qa === 'receita' || qa === 'despesa') {
            abrirModalTransacao(qa);
        }

        // Fechar modal transação
        if (e.target.hasAttribute('data-tx-cancel') || e.target.hasAttribute('data-tx-close')) {
            fecharModalTransacao();
        }

        // Abrir modal transação a partir da conta
        if (e.target.hasAttribute('data-tx-open')) {
            const contaId = parseInt(e.target.getAttribute('data-conta-id'));
            const contaTipo = e.target.getAttribute('data-conta-tipo');
            const defaultTipo = contaTipo === 'cartao' ? 'despesa' : 'receita';
            abrirModalTransacao(defaultTipo, contaId, contaTipo);
        }
    });

    // Event delegation para inputs de saldo (change event)
    document.addEventListener("change", async (e) => {
        if (e.target.hasAttribute("data-input-saldo")) {
            const id = e.target.getAttribute("data-conta-id");
            const valor = e.target.value;
            await atualizarSaldoConta(id, valor);
        }
    });
});
// Toggle tipo dentro do modal de transação com feedback visual
document.addEventListener('click', (e) => {
    const tipoBtn = e.target.closest('[data-tx-tipo]');
    if (!tipoBtn) return;

    const tipo = tipoBtn.getAttribute('data-tx-tipo');
    const form = document.getElementById('form-transacao');
    if (!form) return;

    form.tipo.value = tipo;

    // Atualizar visual dos botões
    const btnReceita = document.getElementById('btn-tipo-receita');
    const btnDespesa = document.getElementById('btn-tipo-despesa');

    if (btnReceita && btnDespesa) {
        const receitaAtiva = tipo === 'receita';
        btnReceita.className = 'tx-type-base tx-type-inactive';
        btnDespesa.className = 'tx-type-base tx-type-inactive';
        if (receitaAtiva) {
            btnReceita.className = 'tx-type-base tx-type-receita-active';
            btnReceita.setAttribute('aria-pressed', 'true');
            btnDespesa.setAttribute('aria-pressed', 'false');
        } else {
            btnDespesa.className = 'tx-type-base tx-type-despesa-active';
            btnReceita.setAttribute('aria-pressed', 'false');
            btnDespesa.setAttribute('aria-pressed', 'true');
        }
    }
});

// Submit form nova transação
const formTx = document.getElementById('form-transacao');
if (formTx) {
    formTx.addEventListener('submit', salvarTransacao);
}

// Carregar sugestões de categorias para autocomplete
async function carregarSugestoesCategorias() {
    try {
        const response = await fetchWithCSRF('/api/categorias/sugestoes');
        if (response.ok) {
            const categorias = await response.json();
            const datalist = document.getElementById('categorias-list');
            if (datalist) {
                datalist.innerHTML = categorias.map(cat => `<option value="${cat}">`).join('');
            }
        }
    } catch (error) {
        LOG.error('Erro ao carregar sugestões de categorias:', error);
    }
}

function abrirModalTransacao(tipo, contaId, contaTipo) {
    const modal = document.getElementById('modal-transacao');
    const form = document.getElementById('form-transacao');
    const select = document.getElementById('tx-conta-select');
    if (!modal || !form || !select) return;

    // Carregar sugestões de categorias
    carregarSugestoesCategorias();

    // Preencher contas
    select.innerHTML = STATE.contas
        .filter(c => c.ativo === undefined || c.ativo === 1)
        .map(c => `<option value="${c.id}">${c.nome}</option>`)
        .join('');
    // Tipo preselecionado
    form.tipo.value = tipo || 'receita';

    // Atualizar visual dos botões de tipo (alto contraste + acessibilidade)
    const btnReceita = document.getElementById('btn-tipo-receita');
    const btnDespesa = document.getElementById('btn-tipo-despesa');
    if (btnReceita && btnDespesa) {
        const receitaAtiva = form.tipo.value === 'receita';

        // Resetar para base + inativo
        btnReceita.className = 'tx-type-base tx-type-inactive';
        btnDespesa.className = 'tx-type-base tx-type-inactive';

        if (receitaAtiva) {
            btnReceita.className = 'tx-type-base tx-type-receita-active';
            btnReceita.setAttribute('aria-pressed', 'true');
            btnDespesa.setAttribute('aria-pressed', 'false');
        } else {
            btnDespesa.className = 'tx-type-base tx-type-despesa-active';
            btnReceita.setAttribute('aria-pressed', 'false');
            btnDespesa.setAttribute('aria-pressed', 'true');
        }
    }

    // Conta preselecionada (quando chamada a partir da lista de contas)
    if (contaId) {
        select.value = String(contaId);
    }
    // Para cartão, por padrão não marcar como pago; para corrente, marcar como pago
    const pagoInput = form.querySelector('input[name="pago"]');
    if (pagoInput) {
        if (contaTipo === 'cartao' || form.tipo.value === 'despesa' && STATE.contas.find(c => String(c.id) === String(select.value) && c.tipo_conta === 'cartao')) {
            pagoInput.checked = false;
        } else {
            pagoInput.checked = true;
        }
    }
    modal.classList.remove('hidden');
}

function fecharModalTransacao() {
    const modal = document.getElementById('modal-transacao');
    if (modal) modal.classList.add('hidden');
}

async function salvarTransacao(event) {
    event.preventDefault();
    const form = event.target;

    // Clear previous errors
    form.querySelectorAll('.input-error').forEach(el => el.classList.remove('input-error'));
    form.querySelectorAll('.error-message').forEach(el => el.remove());

    const now = new Date();
    const descricao = form.descricao.value.trim();
    const valorStr = form.valor.value.trim();
    const categoria = form.categoria.value.trim();
    const contaIdStr = form.conta_id.value;

    let hasError = false;

    // Validate required fields
    if (!descricao) {
        showFieldError(form.descricao, 'Descrição é obrigatória');
        hasError = true;
    }

    if (!valorStr) {
        showFieldError(form.valor, 'Valor é obrigatório');
        hasError = true;
    } else {
        const valor = parseFloat(valorStr);
        if (isNaN(valor) || valor <= 0) {
            showFieldError(form.valor, 'Valor deve ser maior que zero');
            hasError = true;
        }
    }

    if (!categoria) {
        showFieldError(form.categoria, 'Categoria é obrigatória');
        hasError = true;
    }

    if (!contaIdStr) {
        showFieldError(form.conta_id, 'Selecione uma conta');
        hasError = true;
    }

    if (hasError) return;

    const payload = {
        tipo: form.tipo.value,
        descricao: descricao,
        valor: parseFloat(valorStr),
        categoria: categoria,
        conta_id: parseInt(contaIdStr),
        pago: !!form.pago.checked,
        mes: now.getMonth() + 1,
        ano: now.getFullYear()
    };

    try {
        LOG.debug('🧾 Salvando transação:', payload);
        await fetchWithCSRF('/api/transacoes', { method: 'POST', body: JSON.stringify(payload) });
        fecharModalTransacao();
        // Atualiza resumo e contas (se visíveis)
        loadResumo();
        const contasPanel = document.querySelector('[data-tab-panel="contas"]');
        if (contasPanel && contasPanel.classList.contains('active')) {
            loadContas();
        }
    } catch (e) {
        const msg = e.message || '';
        if (msg.toLowerCase().includes('limite do plano')) {
            const go = confirm(`${msg}\n\nQuer fazer upgrade para o plano PRO e ter transações ilimitadas?`);
            if (go) upgradeToPro();
        } else {
            alert(`Erro ao salvar transação: ${msg}`);
        }
    }
}

// Delegação de eventos para ações nas transações (toggle/excluir)
document.addEventListener('click', async (e) => {
    // Toggle pago (usa closest para evitar múltiplos disparos em elementos internos)
    const toggleBtn = e.target.closest('[data-tx-toggle]');
    if (toggleBtn) {
        if (toggleBtn.dataset.busy === '1') return; // evita cliques repetidos
        const id = toggleBtn.getAttribute('data-tx-toggle');
        try {
            toggleBtn.dataset.busy = '1';
            toggleBtn.disabled = true;
            await fetchWithCSRF(`/api/transacoes/${id}/toggle`, { method: 'POST' });
            // Recarregar listas
            const contasPanel = document.querySelector('[data-tab-panel="contas"]');
            if (contasPanel && contasPanel.classList.contains('active')) {
                await loadContas();
            }
            const resumoPanel = document.querySelector('[data-tab-panel="resumo"]');
            if (resumoPanel && resumoPanel.classList.contains('active')) {
                await loadResumo();
            }
        } catch (err) {
            alert(`Erro ao atualizar transação: ${err.message}`);
        } finally {
            toggleBtn.dataset.busy = '0';
            toggleBtn.disabled = false;
        }
        return; // já tratou
    }

    // Excluir transação
    const deleteBtn = e.target.closest('[data-tx-delete]');
    if (deleteBtn) {
        if (!confirm('Excluir esta transação?')) return;
        const id = deleteBtn.getAttribute('data-tx-delete');
        try {
            deleteBtn.dataset.busy = '1';
            deleteBtn.disabled = true;
            await fetchWithCSRF(`/api/transacoes/${id}`, { method: 'DELETE' });
            // Recarregar listas
            const contasPanel = document.querySelector('[data-tab-panel="contas"]');
            if (contasPanel && contasPanel.classList.contains('active')) {
                await loadContas();
            }
            const resumoPanel = document.querySelector('[data-tab-panel="resumo"]');
            if (resumoPanel && resumoPanel.classList.contains('active')) {
                await loadResumo();
            }
        } catch (err) {
            alert(`Erro ao excluir: ${err.message}`);
        } finally {
            deleteBtn.dataset.busy = '0';
            deleteBtn.disabled = false;
        }
    }
});

