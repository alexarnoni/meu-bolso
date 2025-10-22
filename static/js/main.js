// Funções globais para serem acessadas pelo HTML
function toggleDarkMode() {
    const body = document.body;
    const toggle = document.getElementById('darkModeToggle');

    body.classList.add('dark-mode-transition');
    toggle.classList.add('ripple-effect');

    toggle.style.transform = 'scale(0.95)';
    setTimeout(() => {
        toggle.style.transform = 'scale(1.05)';
        setTimeout(() => {
            toggle.style.transform = 'scale(1)';
        }, 150);
    }, 100);

    if (body.classList.contains('dark-mode')) {
        body.classList.remove('dark-mode');
        toggle.innerHTML = '🌙 Modo Noturno';
        toggle.className = 'px-4 py-2 bg-slate-600 text-white rounded-lg hover:bg-slate-700 mode-toggle-animation ripple-effect text-sm';
        localStorage.setItem('darkMode', 'false');
    } else {
        body.classList.add('dark-mode');
        toggle.innerHTML = '☀️ Modo Claro';
        toggle.className = 'px-4 py-2 bg-yellow-600 text-white rounded-lg hover:bg-yellow-700 mode-toggle-animation ripple-effect text-sm';
        localStorage.setItem('darkMode', 'true');
    }

    setTimeout(() => {
        body.classList.remove('dark-mode-transition');
    }, 600);
}

document.addEventListener('DOMContentLoaded', () => {
    console.log('main.js carregado');

    const hoje = new Date();
    const mesTransacao = document.getElementById('mesTransacao');
    if (mesTransacao) {
        mesTransacao.value = hoje.getMonth() + 1;
    }
    const anoTransacao = document.getElementById('anoTransacao');
    if (anoTransacao) {
        anoTransacao.value = hoje.getFullYear();
    }

    const darkMode = localStorage.getItem('darkMode') === 'true';
    if (darkMode) {
        document.body.classList.add('dark-mode');
        const darkModeToggle = document.getElementById('darkModeToggle');
        if (darkModeToggle) {
            darkModeToggle.innerHTML = '☀️ Modo Claro';
            darkModeToggle.className = 'px-4 py-2 bg-yellow-600 text-white rounded-lg hover:bg-yellow-700 mode-toggle-animation ripple-effect text-sm';
        }
    }

    const isParcelamento = document.getElementById('is_parcelamento');
    if (isParcelamento) {
        isParcelamento.addEventListener('change', function () {
            const parcelamentoFields = document.getElementById('parcelamento_fields');
            if (this.checked) {
                parcelamentoFields.classList.remove('hidden');
            } else {
                parcelamentoFields.classList.add('hidden');
            }
        });
    }

    carregarDados();
});

async function carregarDados() {
    const mesSelect = document.getElementById('mesSelect');
    const anoSelect = document.getElementById('anoSelect');
    if (!mesSelect || !anoSelect) return;

    const mes = mesSelect.value;
    const ano = anoSelect.value;
    const url = mes ? `/api/resumo?mes=${mes}&ano=${ano}` : '/api/resumo';

    try {
        const res = await fetch(url);
        if (!res.ok) throw new Error(`HTTP error! status: ${res.status}`);
        const resumo = await res.json();

        document.getElementById('totalReceitas').textContent = formatarMoeda(resumo.receitas);
        document.getElementById('totalDespesas').textContent = formatarMoeda(resumo.despesas);
        document.getElementById('totalEconomia').textContent = formatarMoeda(resumo.economia);
        document.getElementById('saldoAtual').textContent = formatarMoeda(resumo.saldo);

        criarGraficoCategorias();
        criarGraficoMensal();
        carregarComparativo();
        carregarMetas();
        atualizarDashboardContas(resumo.contas);
        await carregarTransacoes();
        await carregarCategorias();
        await carregarContas();
    } catch (error) {
        console.error('Erro ao carregar dados:', error);
    }
}
// Funções que são chamadas por onclick devem ser globais
async function togglePago(id) {
    await fetch(`/api/transacoes/${id}/toggle`, { method: 'POST' });
    carregarDados();
}

async function deletarTransacao(id) {
    if (confirm('⚠️ Tem certeza que deseja deletar esta transação?')) {
        await fetch(`/api/transacoes/${id}`, { method: 'DELETE' });
        carregarDados();
    }
}
function switchTab(tabName) {
    // Esconde todos os conteúdos de aba
    document.querySelectorAll('.tab-content').forEach(content => {
        content.classList.remove('active');
    });

    // Remove a classe 'active' de todos os botões de aba
    document.querySelectorAll('.tab-button').forEach(button => {
        button.classList.remove('active');
    });

    // Mostra o conteúdo da aba selecionada
    const contentToShow = document.getElementById('content-' + tabName);
    if (contentToShow) {
        contentToShow.classList.add('active');
    }

    // Adiciona a classe 'active' ao botão da aba selecionada
    const buttonToActivate = document.getElementById('tab-' + tabName);
    if (buttonToActivate) {
        buttonToActivate.classList.add('active');
    }
}
// Adicione outras funções globais aqui
