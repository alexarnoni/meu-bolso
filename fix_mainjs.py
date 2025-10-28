#!/usr/bin/env python3
# -*- coding: utf-8 -*-

content = r'''"use strict";

// ===== HELPER FUNCTIONS =====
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

function getCSRFToken() {
    return sessionStorage.getItem("csrf_token") || "";
}

async function fetchWithCSRF(url, options = {}) {
    const defaults = {
        headers: { "Content-Type": "application/json", "X-CSRF-Token": getCSRFToken() }
    };
    const merged = { ...defaults, ...options, headers: { ...defaults.headers, ...options.headers } };
    const response = await fetch(url, merged);
    if (!response.ok) {
        const error = await response.json().catch(() => ({ error: "Erro desconhecido" }));
        throw new Error(error.error || `HTTP ${response.status}`);
    }
    return response.json();
}

function formatCurrency(value) {
    return new Intl.NumberFormat("pt-BR", { style: "currency", currency: "BRL" }).format(value);
}

function cardModerno(label, value, emoji, gradient) {
    return `
        <div class="relative overflow-hidden rounded-xl shadow-lg">
            <div class="absolute inset-0 bg-gradient-to-br ${gradient} opacity-90"></div>
            <div class="relative p-6 text-white">
                <div class="flex items-center justify-between mb-2">
                    <p class="text-sm font-medium opacity-90">${label}</p>
                    <span class="text-2xl">${emoji}</span>
                </div>
                <p class="text-3xl font-bold">${formatCurrency(value)}</p>
            </div>
        </div>
    `;
}

function renderContasTableModerna(contas) {
    if (!contas || contas.length === 0) {
        return `
            <div class="text-center py-12">
                <p class="text-6xl mb-4">🏦</p>
                <p class="text-slate-500 dark:text-slate-400 mb-4">Nenhuma conta cadastrada</p>
                <button onclick="alert('Funcionalidade em breve!')" class="px-4 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors">
                    + Adicionar Primeira Conta
                </button>
            </div>
        `;
    }
    
    return contas.map(conta => {
        const inicial = conta.nome.charAt(0).toUpperCase();
        const saldoColor = conta.saldo >= 0 ? "text-green-600 dark:text-green-400" : "text-red-600 dark:text-red-400";
        return `
            <div class="flex items-center justify-between p-4 bg-slate-50 dark:bg-slate-800 rounded-lg hover:bg-slate-100 dark:hover:bg-slate-700 transition-colors">
                <div class="flex items-center gap-3">
                    <div class="w-10 h-10 rounded-full bg-gradient-to-br from-blue-500 to-purple-600 flex items-center justify-center text-white font-bold">
                        ${inicial}
                    </div>
                    <div>
                        <p class="font-medium text-slate-900 dark:text-white">${conta.nome}</p>
                        <p class="text-sm text-slate-500 dark:text-slate-400">${conta.tipo || 'Conta Corrente'}</p>
                    </div>
                </div>
                <p class="font-bold ${saldoColor}">${formatCurrency(conta.saldo)}</p>
            </div>
        `;
    }).join('');
}

// ===== DATA LOADING =====
async function loadResumo() {
    const container = document.getElementById("resumo-content");
    if (!container) return;
    
    container.innerHTML = '<div class="flex justify-center items-center h-64"><div class="animate-spin rounded-full h-16 w-16 border-b-4 border-blue-600"></div></div>';
    
    try {
        const now = new Date();
        const mes = now.getMonth() + 1;
        const ano = now.getFullYear();
        const data = await fetch(`/api/resumo?mes=${mes}&ano=${ano}`).then(r => r.json());
        
        const receitas = data.totais?.receitas || 0;
        const despesas = data.totais?.despesas || 0;
        const economia = receitas - despesas;
        const saldo = data.totais?.saldo || 0;
        
        const economiaGradient = economia >= 0 ? "from-blue-500 to-cyan-600" : "from-orange-500 to-red-600";
        
        const cards = `
            <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
                ${cardModerno("Receitas", receitas, "💰", "from-green-500 to-green-600")}
                ${cardModerno("Despesas", despesas, "💸", "from-red-500 to-red-600")}
                ${cardModerno("Economia", economia, "📊", economiaGradient)}
                ${cardModerno("Saldo Total", saldo, "💎", "from-purple-500 to-purple-600")}
            </div>
        `;
        
        const contasHtml = renderContasTableModerna(data.contas || []);
        
        container.innerHTML = `
            ${cards}
            <div class="bg-white dark:bg-slate-800 rounded-xl shadow-lg border border-slate-200 dark:border-slate-700 p-8">
                <h3 class="text-xl font-bold text-slate-900 dark:text-white mb-6 flex items-center gap-2">
                    <span>🏦</span> Minhas Contas
                </h3>
                <div class="space-y-3">
                    ${contasHtml}
                </div>
            </div>
        `;
    } catch (error) {
        container.innerHTML = `
            <div class="bg-red-50 dark:bg-red-900/20 rounded-xl p-8 text-center">
                <p class="text-6xl mb-4">⚠️</p>
                <p class="text-red-600 dark:text-red-400">${error.message}</p>
            </div>
        `;
    }
}

async function loadContas() {
    const container = document.getElementById("contas-content");
    if (!container) return;
    
    container.innerHTML = '<div class="flex justify-center items-center h-64"><div class="animate-spin rounded-full h-16 w-16 border-b-4 border-blue-600"></div></div>';
    
    try {
        const data = await fetch("/api/contas").then(r => r.json());
        const contasHtml = renderContasTableModerna(data);
        container.innerHTML = `<div class="space-y-3">${contasHtml}</div>`;
    } catch (error) {
        container.innerHTML = `
            <div class="bg-red-50 dark:bg-red-900/20 rounded-xl p-8 text-center">
                <p class="text-6xl mb-4">⚠️</p>
                <p class="text-red-600 dark:text-red-400">${error.message}</p>
            </div>
        `;
    }
}

async function loadRelatorios() {
    const container = document.getElementById("relatorios-content");
    if (!container) return;
    
    container.innerHTML = '<div class="flex justify-center items-center h-64"><div class="animate-spin rounded-full h-16 w-16 border-b-4 border-blue-600"></div></div>';
    
    try {
        const [categorias, mensal] = await Promise.all([
            fetch("/api/graficos/categorias").then(r => r.json()),
            fetch("/api/graficos/mensal").then(r => r.json())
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
function switchTab(tabId) {
    const allPanels = document.querySelectorAll("[role='tabpanel']");
    const allTabs = document.querySelectorAll("[role='tab']");
    
    allPanels.forEach(hidePanel);
    allTabs.forEach(tab => {
        tab.classList.remove("border-blue-600", "text-blue-600", "dark:border-blue-400", "dark:text-blue-400");
        tab.classList.add("border-transparent", "text-slate-600", "dark:text-slate-400");
        tab.setAttribute("aria-selected", "false");
    });
    
    const panel = document.getElementById(tabId);
    const tab = document.querySelector(`[data-tab="${tabId}"]`);
    
    if (panel) showPanel(panel);
    if (tab) {
        tab.classList.add("border-blue-600", "text-blue-600", "dark:border-blue-400", "dark:text-blue-400");
        tab.classList.remove("border-transparent", "text-slate-600", "dark:text-slate-400");
        tab.setAttribute("aria-selected", "true");
    }
    
    try { localStorage.setItem("activeTab", tabId); } catch { }
    
    triggerDataLoad(tabId);
}

function triggerDataLoad(tabId) {
    switch (tabId) {
        case "resumo": loadResumo(); break;
        case "contas": loadContas(); break;
        case "relatorios": loadRelatorios(); break;
    }
}

// ===== INITIALIZATION =====
document.addEventListener("DOMContentLoaded", async () => {
    // Fetch CSRF token
    try {
        const csrfData = await fetch("/api/csrf").then(r => r.json());
        sessionStorage.setItem("csrf_token", csrfData.csrf_token);
    } catch (error) {
        console.error("Erro ao carregar CSRF token:", error);
    }
    
    // Apply saved theme
    const savedTheme = localStorage.getItem("theme") || "light";
    applyTheme(savedTheme);
    const themeToggle = document.getElementById("theme-toggle");
    if (themeToggle) {
        themeToggle.checked = savedTheme === "dark";
        themeToggle.addEventListener("change", (e) => {
            applyTheme(e.target.checked ? "dark" : "light");
        });
    }
    
    // Setup tab navigation
    document.querySelectorAll("[role='tab']").forEach(tab => {
        tab.addEventListener("click", () => {
            const tabId = tab.getAttribute("data-tab");
            if (tabId) switchTab(tabId);
        });
    });
    
    // Restore last active tab or default to resumo
    const lastTab = localStorage.getItem("activeTab") || "resumo";
    switchTab(lastTab);
});
'''

with open('static/js/main.js', 'w', encoding='utf-8') as f:
    f.write(content)

print('✅ Arquivo main.js criado com sucesso!')
