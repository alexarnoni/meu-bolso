console.log('main.js carregado');

// Corrigir problemas de encoding
// Ã© → é, Ã§ → ç, Ã£ → ã, Ã¡ → á, Ãº → ú, Ã³ → ó, Ãª → ê

// Inicializar mês/ano atual
const hoje = new Date();
document.getElementById('mesTransacao').value = hoje.getMonth() + 1;
document.getElementById('anoTransacao').value = hoje.getFullYear();

// Inicializar modo noturno
const darkMode = localStorage.getItem('darkMode') === 'true';
if (darkMode) {
    document.body.classList.add('dark-mode');
    document.getElementById('darkModeToggle').innerHTML = '☀️ Modo Claro';
    document.getElementById('darkModeToggle').className = 'px-4 py-2 bg-yellow-600 text-white rounded-lg hover:bg-yellow-700 mode-toggle-animation ripple-effect text-sm';
}

// Toggle modo noturno com animações
function toggleDarkMode() {
    const body = document.body;
    const toggle = document.getElementById('darkModeToggle');

    // Adicionar classe de transição
    body.classList.add('dark-mode-transition');

    // Efeito de ondulação
    toggle.classList.add('ripple-effect');

    // Animação do botão
    toggle.style.transform = 'scale(0.95)';
    setTimeout(() => {
        toggle.style.transform = 'scale(1.05)';
        setTimeout(() => {
            toggle.style.transform = 'scale(1)';
        }, 150);
    }, 100);

    if (body.classList.contains('dark-mode')) {
        // Transição para modo claro
        body.classList.remove('dark-mode');
        toggle.innerHTML = '🌙 Modo Noturno';
        toggle.className = 'px-4 py-2 bg-slate-600 text-white rounded-lg hover:bg-slate-700 mode-toggle-animation ripple-effect text-sm';
        localStorage.setItem('darkMode', 'false');

        // Efeito de "despertar"
        setTimeout(() => {
            body.style.background = 'linear-gradient(to bottom right, #f8fafc, #e2e8f0)';
            setTimeout(() => {
                body.style.background = '';
            }, 500);
        }, 100);
    } else {
        // Transição para modo noturno
        body.classList.add('dark-mode');
        toggle.innerHTML = '☀️ Modo Claro';
        toggle.className = 'px-4 py-2 bg-yellow-600 text-white rounded-lg hover:bg-yellow-700 mode-toggle-animation ripple-effect text-sm';
        localStorage.setItem('darkMode', 'true');

        // Efeito de "adormecer"
        setTimeout(() => {
            body.style.background = 'linear-gradient(to bottom right, #1a202c, #2d3748)';
            setTimeout(() => {
                body.style.background = '';
            }, 500);
        }, 100);
    }

    // Remover classe de transição após a animação
    setTimeout(() => {
        body.classList.remove('dark-mode-transition');
    }, 600);
}

// Toggle campos de parcelamento
document.getElementById('is_parcelamento').addEventListener('change', function () {
    const parcelamentoFields = document.getElementById('parcelamento_fields');
    if (this.checked) {
        parcelamentoFields.classList.remove('hidden');
    } else {
        parcelamentoFields.classList.add('hidden');
    }
});

// Carregar dados
async function carregarDados() {
    const mes = document.getElementById('mesSelect').value;
    const ano = document.getElementById('anoSelect').value;

    const url = mes ? `/api/resumo?mes=${mes}&ano=${ano}` : '/api/resumo';
    let resumo;
    try {
        const res = await fetch(url);
        if (!res.ok) {
            throw new Error(`HTTP error! status: ${res.status}`);
        }
        resumo = await res.json();
    } catch (error) {
        console.error('Erro ao carregar dados:', error);
        // Use default values if API fails
        resumo = {
            receitas: 0.0,
            despesas: 0.0,
            economia: 0.0,
            saldo: 0.0,
            contas: []
        };
    }
    try {
        console.log('Iniciando carregamento de dados...'); // Debug
        const mes = document.getElementById('mesSelect').value;
        const ano = document.getElementById('anoSelect').value;

        const url = mes ? `/api/resumo?mes=${mes}&ano=${ano}` : '/api/resumo';
        console.log('URL do resumo:', url); // Debug
        const res = await fetch(url);
        console.log('Resposta do resumo:', res.status); // Debug

        if (!res.ok) {
            throw new Error(`HTTP error! status: ${res.status}`);
        }

        const resumo = await res.json();
        console.log('Resumo carregado:', resumo); // Debug

        // Atualizar cards
        document.getElementById('totalReceitas').textContent = formatarMoeda(resumo.receitas);
        document.getElementById('totalDespesas').textContent = formatarMoeda(resumo.despesas);
        document.getElementById('totalEconomia').textContent = formatarMoeda(resumo.economia);
        document.getElementById('saldoAtual').textContent = formatarMoeda(resumo.saldo);

        // Atualizar gráficos
        criarGraficoCategorias();
        criarGraficoMensal();

        // Atualizar comparativo
        carregarComparativo();

        // Atualizar metas
        carregarMetas();

        // Atualizar dashboard de contas
        atualizarDashboardContas(resumo.contas);

        // Carregar transações
        await carregarTransacoes();
        await carregarCategorias();
        await carregarContas();
    } catch (error) {
        console.error('Erro ao carregar dados:', error);
    }
}

async function carregarTransacoes() {
    const mes = document.getElementById('mesSelect').value;
    const ano = document.getElementById('anoSelect').value;

    let url = '/api/transacoes';
    if (mes && ano) {
        url += `?mes=${mes}&ano=${ano}`;
    }

    let transacoes = [];
    try {
        const res = await fetch(url);
        if (!res.ok) {
            throw new Error(`HTTP error! status: ${res.status}`);
        }
        transacoes = await res.json();
    } catch (error) {
        console.error('Erro ao carregar transações:', error);
        transacoes = [];
    }

    const pendentes = transacoes.filter(t => !t.pago);
    const pagas = transacoes.filter(t => t.pago);

    // Atualizar estatísticas
    document.getElementById('totalTransacoes').textContent = transacoes.length;
    document.getElementById('totalPendentes').textContent = pendentes.length;
    document.getElementById('totalPagas').textContent = pagas.length;
    document.getElementById('badgePendentes').textContent = pendentes.length;
    document.getElementById('badgePagas').textContent = pagas.length;

    renderizarTransacoes(pendentes, 'listaPendentes');
    renderizarTransacoes(pagas, 'listaPagas');
}

async function carregarCategorias() {
    let categorias = [];
    try {
        const res = await fetch('/api/categorias');
        if (!res.ok) {
            throw new Error(`HTTP error! status: ${res.status}`);
        }
        categorias = await res.json();
    } catch (error) {
        console.error('Erro ao carregar categorias:', error);
        categorias = [];
    }

    // Atualizar estatística
    document.getElementById('totalCategorias').textContent = categorias.length;

    // Atualizar select
    const select = document.getElementById('categoria');
    select.innerHTML = categorias.map(cat => `<option value="${cat}">${cat}</option>`).join('');

    // Atualizar lista visual de categorias
    const listaCat = document.getElementById('listaCategorias');
    listaCat.innerHTML = categorias.map(cat =>
        `<span class="px-3 py-1 bg-blue-100 text-blue-700 rounded-full text-sm">${cat}</span>`
    ).join('');
}

async function carregarContas() {
    try {
        console.log('Iniciando carregamento de contas...'); // Debug
        const res = await fetch('/api/contas');
        console.log('Resposta da API contas:', res.status, res.statusText); // Debug

        if (!res.ok) {
            const errorText = await res.text();
            console.error('Erro na API contas:', res.status, res.statusText);
            console.error('Detalhes do erro:', errorText);
            throw new Error(`HTTP error! status: ${res.status}`);
        }

        const contas = await res.json();
        console.log('Contas carregadas:', contas); // Debug

        // Atualizar select de contas principal
        const select = document.getElementById('conta');
        if (select) {
            if (contas && contas.length > 0) {
                select.innerHTML = contas.map(conta => `<option value="${conta.id}">${conta.nome}</option>`).join('');
                console.log('Select de contas atualizado com', contas.length, 'contas'); // Debug
            } else {
                select.innerHTML = '<option value="">Nenhuma conta disponível</option>';
                console.log('Nenhuma conta encontrada'); // Debug
            }
        } else {
            console.error('Elemento select com id "conta" não encontrado'); // Debug
        }

        // Atualizar select de contas do modal de edição
        const selectEdit = document.getElementById('editConta');
        if (selectEdit) {
            if (contas && contas.length > 0) {
                selectEdit.innerHTML = contas.map(conta => `<option value="${conta.id}">${conta.nome}</option>`).join('');
            } else {
                selectEdit.innerHTML = '<option value="">Nenhuma conta disponível</option>';
            }
        }

        // Atualizar lista de contas no modal
        const listaContainer = document.getElementById('listaContas');
        if (listaContainer) {
            if (contas && contas.length > 0) {
                listaContainer.innerHTML = contas.map(conta => `
                    <div class="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                        <div class="flex items-center gap-3">
                            <div class="w-4 h-4 rounded-full" style="background-color: ${conta.cor}"></div>
                            <div>
                                <span class="font-semibold text-slate-800">${conta.nome}</span>
                                <span class="text-sm text-slate-600 ml-2">R$ ${conta.saldo_atual.toFixed(2)}</span>
                            </div>
                        </div>
                        <div class="flex gap-2">
                            <button onclick="editarConta(${conta.id})" class="px-3 py-1 bg-blue-600 hover:bg-blue-700 text-white rounded text-sm">
                                ✏️
                            </button>
                            <button onclick="deletarConta(${conta.id})" class="px-3 py-1 bg-red-600 hover:bg-red-700 text-white rounded text-sm">
                                🗑️
                            </button>
                        </div>
                    </div>
                `).join('');
            } else {
                listaContainer.innerHTML = '<p class="text-slate-400 text-center py-8">Nenhuma conta cadastrada</p>';
            }
        }
    } catch (error) {
        console.error('Erro ao carregar contas:', error);
        // Mostrar erro no select de contas
        const select = document.getElementById('conta');
        if (select) {
            select.innerHTML = '<option value="">Erro ao carregar contas</option>';
        }
    }
}

function atualizarDashboardContas(contas) {
    const container = document.getElementById('dashboardContas');
    if (!container) {
        console.error('Container dashboardContas não encontrado');
        return;
    }

    if (!contas || contas.length === 0) {
        container.innerHTML = '<p class="text-gray-500 col-span-full text-center">Nenhuma conta encontrada</p>';
        return;
    }

    // Separar por tipo
    const correntes = contas.filter(c => c.tipo_conta === 'corrente');
    const cartoes = contas.filter(c => c.tipo_conta === 'cartao');

    let html = '';

    // Contas Correntes
    if (correntes.length > 0) {
        html += '<div class="col-span-full"><h4 class="text-sm font-bold text-slate-600 mb-2">💵 Contas Correntes</h4></div>';
        correntes.forEach(conta => {
            html += `
                <div class="bg-white p-4 rounded-lg border-2 shadow-sm hover:shadow-md transition-shadow">
                    <div class="flex items-center justify-between mb-2">
                        <h4 class="font-semibold text-slate-800 text-sm">${conta.nome}</h4>
                        <div class="w-3 h-3 rounded-full" style="background-color: ${conta.cor}"></div>
                    </div>
                    <p class="text-xl font-bold ${conta.saldo_atual >= 0 ? 'text-green-600' : 'text-red-600'}">
                        ${formatarMoeda(conta.saldo_atual)}
                    </p>
                </div>
            `;
        });
    }

    // Cartões de Crédito
    if (cartoes.length > 0) {
        html += '<div class="col-span-full mt-4"><h4 class="text-sm font-bold text-slate-600 mb-2">💳 Cartões de Crédito</h4></div>';
        cartoes.forEach(conta => {
            // Calcular limite usado (soma das transações não pagas)
            fetch(`/api/contas/${conta.id}/fatura`)
                .then(res => res.json())
                .then(data => {
                    const usado = data.conta.limite_usado;
                    const disponivel = data.conta.limite_disponivel;
                    const percentual = (usado / conta.limite_total) * 100;

                    const cardHtml = `
                        <div class="bg-white p-4 rounded-lg border-2 shadow-sm hover:shadow-md transition-shadow">
                            <div class="flex items-center justify-between mb-2">
                                <h4 class="font-semibold text-slate-800 text-sm">${conta.nome}</h4>
                                <div class="w-3 h-3 rounded-full" style="background-color: ${conta.cor}"></div>
                            </div>
                            <div class="text-xs text-slate-600 mb-2">
                                Limite: ${formatarMoeda(conta.limite_total)}
                            </div>
                            <div class="mb-2">
                                <div class="flex justify-between text-xs text-slate-600 mb-1">
                                    <span>Usado: ${formatarMoeda(usado)}</span>
                                    <span>${percentual.toFixed(0)}%</span>
                                </div>
                                <div class="w-full bg-slate-200 rounded-full h-2">
                                    <div class="bg-gradient-to-r from-blue-500 to-purple-600 h-2 rounded-full" 
                                         style="width: ${Math.min(percentual, 100)}%"></div>
                                </div>
                            </div>
                            <div class="text-sm font-bold ${disponivel >= 0 ? 'text-green-600' : 'text-red-600'}">
                                Disponível: ${formatarMoeda(disponivel)}
                            </div>
                            <button onclick="verFatura(${conta.id})" 
                                    class="mt-2 w-full px-3 py-1 bg-blue-600 text-white rounded text-xs hover:bg-blue-700">
                                📋 Ver Fatura
                            </button>
                        </div>
                    `;

                    // Adicionar card do cartão
                    const tempDiv = document.createElement('div');
                    tempDiv.innerHTML = cardHtml;
                    container.appendChild(tempDiv.firstElementChild);
                });
        });
    }

    container.innerHTML = html;
}

function abrirModalContas() {
    document.getElementById('modalContas').classList.remove('hidden');
    resetarFormularioContas(); // Resetar formulário para modo de criação
    carregarContas(); // Carregar lista de contas
}

async function verFatura(cartaoId) {
    const mes = new Date().getMonth() + 1;
    const ano = new Date().getFullYear();

    const res = await fetch(`/api/contas/${cartaoId}/fatura?mes=${mes}&ano=${ano}`);
    const data = await res.json();

    // Criar modal de fatura
    const transacoesHtml = data.fatura.transacoes.map(t => `
        <div class="flex justify-between py-2 border-b">
            <span>${t.descricao}</span>
            <span class="font-bold">${formatarMoeda(t.valor)}</span>
        </div>
    `).join('');

    const modalHtml = `
        <div class="fixed inset-0 bg-black bg-opacity-50 z-50 flex items-center justify-center p-4" onclick="fecharModalFatura()">
            <div class="bg-white rounded-lg max-w-2xl w-full max-h-[90vh] overflow-y-auto" onclick="event.stopPropagation()">
                <div class="p-6">
                    <div class="flex justify-between items-center mb-6">
                        <h2 class="text-2xl font-bold">💳 Fatura ${data.conta.nome}</h2>
                        <button onclick="fecharModalFatura()" class="text-slate-400 hover:text-slate-600 text-2xl">&times;</button>
                    </div>
                    
                    <div class="grid grid-cols-2 gap-4 mb-6">
                        <div class="bg-blue-50 p-4 rounded-lg">
                            <p class="text-sm text-blue-600">Limite Total</p>
                            <p class="text-xl font-bold text-blue-700">${formatarMoeda(data.conta.limite_total)}</p>
                        </div>
                        <div class="bg-purple-50 p-4 rounded-lg">
                            <p class="text-sm text-purple-600">Disponível</p>
                            <p class="text-xl font-bold text-purple-700">${formatarMoeda(data.conta.limite_disponivel)}</p>
                        </div>
                    </div>
                    
                    <div class="bg-amber-50 border-2 border-amber-200 p-4 rounded-lg mb-6">
                        <div class="flex justify-between items-center">
                            <div>
                                <p class="text-sm text-amber-600">Fatura ${data.fatura.mes}/${data.fatura.ano}</p>
                                <p class="text-2xl font-bold text-amber-700">${formatarMoeda(data.fatura.total)}</p>
                                <p class="text-xs text-amber-600 mt-1">Vencimento: ${data.conta.dia_vencimento}/${data.fatura.mes}/${data.fatura.ano}</p>
                            </div>
                            <button onclick="pagarFatura(${cartaoId}, ${data.fatura.mes}, ${data.fatura.ano}, ${data.fatura.pendente})" 
                                    class="px-6 py-3 bg-green-600 text-white rounded-lg hover:bg-green-700 font-semibold"
                                    ${data.fatura.pendente <= 0 ? 'disabled' : ''}>
                                💰 Pagar Fatura
                            </button>
                        </div>
                    </div>
                    
                    <div>
                        <h3 class="font-bold mb-3">📋 Transações da Fatura</h3>
                        <div class="space-y-2">
                            ${transacoesHtml || '<p class="text-slate-400 text-center py-4">Nenhuma transação</p>'}
                        </div>
                    </div>
                </div>
            </div>
        </div>
    `;

    // Adicionar modal ao body
    const modalDiv = document.createElement('div');
    modalDiv.id = 'modalFatura';
    modalDiv.innerHTML = modalHtml;
    document.body.appendChild(modalDiv);
}

function fecharModalFatura() {
    const modal = document.getElementById('modalFatura');
    if (modal) {
        modal.remove();
    }
}

async function pagarFatura(cartaoId, mes, ano, valor) {
    // Buscar contas correntes para escolher
    const res = await fetch('/api/contas');
    const contas = await res.json();
    const correntes = contas.filter(c => c.tipo_conta === 'corrente');

    if (correntes.length === 0) {
        alert('❌ Você não tem contas correntes para pagar a fatura!');
        return;
    }

    // Criar select de contas
    const contasHtml = correntes.map(c =>
        `<option value="${c.id}">${c.nome} - ${formatarMoeda(c.saldo_atual)}</option>`
    ).join('');

    const contaSelecionada = prompt(`Selecione o ID da conta:\n${correntes.map((c, i) => `${i + 1}. ${c.nome}`).join('\n')}`);

    if (!contaSelecionada) return;

    const contaId = correntes[parseInt(contaSelecionada) - 1]?.id;

    if (!contaId) {
        alert('❌ Conta inválida');
        return;
    }

    if (confirm(`Pagar fatura de ${formatarMoeda(valor)}?`)) {
        const resPagar = await fetch(`/api/contas/${cartaoId}/pagar-fatura`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ conta_origem_id: contaId, mes, ano })
        });

        const result = await resPagar.json();

        if (result.success) {
            alert(`✅ ${result.message}`);
            fecharModalFatura();
            carregarDados();
        } else {
            alert(`❌ Erro: ${result.error}`);
        }
    }
}

function fecharModalContas() {
    document.getElementById('modalContas').classList.add('hidden');
}

async function carregarFormularioContas() {
    try {
        const res = await fetch('/api/contas');
        const contas = await res.json();

        const container = document.getElementById('formularioContas');
        if (container) {
            container.innerHTML = contas.map(conta => `
            <div class="flex items-center gap-4 p-4 bg-slate-50 rounded-lg">
                <div class="w-6 h-6 rounded-full" style="background-color: ${conta.cor}"></div>
                <div class="flex-1">
                    <label class="block text-sm font-medium text-slate-700 mb-1">${conta.nome}</label>
                    <input type="number" id="saldo_${conta.id}" step="0.01" value="${conta.saldo_atual}" 
                           class="w-full px-3 py-2 border-2 border-slate-300 rounded-lg focus:border-blue-500 focus:outline-none">
                </div>
            </div>
        `).join('');
        } else {
            console.warn('Elemento formularioContas não encontrado');
        }
    } catch (error) {
        console.error('Erro ao carregar formulário de contas:', error);
    }

    async function salvarSaldosContas() {
        const res = await fetch('/api/contas');
        const contas = await res.json();

        const alteracoes = contas.map(conta => {
            const novoSaldo = parseFloat(document.getElementById(`saldo_${conta.id}`).value);
            return {
                id: conta.id,
                saldo_atual: novoSaldo
            };
        });

        const response = await fetch('/api/contas/saldos', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ alteracoes })
        });

        if (response.ok) {
            fecharModalContas();
            carregarDados();
        } else {
            alert('Erro ao salvar saldos!');
        }
    }

    function renderizarTransacoes(transacoes, containerId) {
        const container = document.getElementById(containerId);

        if (transacoes.length === 0) {
            container.innerHTML = '<p class="text-slate-400 text-center py-8">Nenhuma transação</p>';
            return;
        }

        container.innerHTML = transacoes.map(t => `
        <div class="flex items-center justify-between p-3 rounded-lg ${t.tipo === 'receita' ? 'bg-green-50 border-2 border-green-200' : 'bg-red-50 border-2 border-red-200'} fade-in hover:shadow-md transition-shadow">
            <div class="flex-1">
                <div class="flex items-center gap-2 mb-1">
                    <span class="font-semibold text-slate-800">${t.descricao}</span>
                    <span class="text-xs px-2 py-1 bg-slate-200 text-slate-700 rounded-full">${t.categoria}</span>
                    <span class="text-xs px-2 py-1 rounded-full text-white" style="background-color: ${t.conta_cor || '#6B7280'}">${t.conta_nome || 'N/A'}</span>
                    ${t.is_parcelamento ? `<span class="text-xs px-2 py-1 bg-blue-200 text-blue-700 rounded-full">📅 ${t.parcela_atual}/${t.total_parcelas}</span>` : ''}
                </div>
                <p class="text-sm text-slate-600">📅 ${t.mes}/${t.ano}</p>
            </div>
            <div class="flex items-center gap-2">
                <span class="font-bold ${t.tipo === 'receita' ? 'text-green-700' : 'text-red-700'} text-lg">
                    ${formatarMoeda(t.valor)}
                </span>
                <button onclick="togglePago(${t.id})" class="px-3 py-2 ${t.pago ? 'bg-slate-400 hover:bg-slate-500' : 'bg-blue-600 hover:bg-blue-700'} text-white rounded transition-colors text-sm font-medium">
                    ${t.pago ? '↩️ Desfazer' : '✓ Pagar'}
                </button>
                <button onclick="editarTransacao(${t.id})" class="px-3 py-2 bg-amber-600 text-white rounded hover:bg-amber-700 transition-colors text-sm font-medium">
                    ✏️
                </button>
                <button onclick="deletarTransacao(${t.id})" class="px-3 py-2 bg-red-600 text-white rounded hover:bg-red-700 transition-colors text-sm font-medium">
                    🗑️
                </button>
            </div>
        </div>
    `).join('');
    }

    async function togglePago(id) {
        await fetch(`/api/transacoes/${id}/toggle`, { method: 'POST' });
        carregarDados();
        atualizarResumo();
    }

    async function deletarTransacao(id) {
        if (confirm('⚠️ Tem certeza que deseja deletar esta transação?')) {
            await fetch(`/api/transacoes/${id}`, { method: 'DELETE' });
            carregarDados();
            atualizarResumo();
        }
    }

    async function editarTransacao(id) {
        // Buscar dados da transação
        const mes = document.getElementById('mesSelect').value;
        const ano = document.getElementById('anoSelect').value;
        const url = mes && ano ? `/api/transacoes?mes=${mes}&ano=${ano}` : '/api/transacoes';

        const res = await fetch(url);
        const data = await res.json(); // data é um array de transações
        const transacao = (Array.isArray(data) ? data : []).find(t => t.id === id);

        if (!transacao) {
            alert('Transação não encontrada!');
            return;
        }

        // Preencher modal
        document.getElementById('editTransacaoId').value = transacao.id;
        document.getElementById('editTipo').value = transacao.tipo;
        document.getElementById('editDescricao').value = transacao.descricao;
        document.getElementById('editValor').value = transacao.valor;
        document.getElementById('editCategoria').value = transacao.categoria;
        document.getElementById('editConta').value = transacao.conta_id;
        document.getElementById('editMes').value = transacao.mes;
        document.getElementById('editAno').value = transacao.ano;
        document.getElementById('editPago').checked = transacao.pago;

        // Abrir modal
        document.getElementById('modalEditarTransacao').classList.remove('hidden');
    }

    function fecharModalEditar() {
        document.getElementById('modalEditarTransacao').classList.add('hidden');
    }

    async function salvarEdicaoTransacao() {
        const id = document.getElementById('editTransacaoId').value;
        const dados = {
            descricao: document.getElementById('editDescricao').value,
            valor: parseFloat(document.getElementById('editValor').value),
            categoria: document.getElementById('editCategoria').value,
            conta_id: parseInt(document.getElementById('editConta').value),
            mes: parseInt(document.getElementById('editMes').value),
            ano: parseInt(document.getElementById('editAno').value),
            pago: document.getElementById('editPago').checked
        };

        // Validações
        if (!dados.descricao || !dados.categoria) {
            alert('Preencha todos os campos obrigatórios!');
            return;
        }

        if (dados.valor <= 0) {
            alert('Valor deve ser maior que zero!');
            return;
        }

        try {
            const res = await fetch(`/api/transacoes/${id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(dados)
            });

            const result = await res.json();

            if (result.success) {
                fecharModalEditar();
                carregarDados();
                atualizarResumo();
                alert('✅ Transação atualizada com sucesso!');
            } else {
                alert('❌ Erro: ' + result.error);
            }
        } catch (error) {
            alert('❌ Erro ao atualizar transação!');
        }
    }

    async function adicionarCategoria() {
        const nome = document.getElementById('novaCategoria').value.trim();
        if (!nome) {
            alert('Digite o nome da categoria!');
            return;
        }

        const res = await fetch('/api/categorias', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ nome })
        });

        if (res.ok) {
            document.getElementById('novaCategoria').value = '';
            carregarDados();
            atualizarResumo();
        } else {
            alert('Erro ao adicionar categoria. Ela já existe?');
        }
    }

    function limparFiltros() {
        document.getElementById('mesSelect').value = '';
        document.getElementById('anoSelect').value = '2025';
        carregarDados();
    }

    function formatarMoeda(valor) {
        return valor.toLocaleString('pt-BR', { style: 'currency', currency: 'BRL' });
    }

    async function logout() {
        if (confirm('Tem certeza que deseja sair?')) {
            await fetch('/logout', { method: 'POST' });
            window.location.href = '/login';
        }
    }

    // Funções do modal de senha
    function abrirModalSenha() {
        document.getElementById('modalSenha').classList.remove('hidden');
        document.getElementById('formSenha').reset();
        document.getElementById('erroSenha').classList.add('hidden');
        document.getElementById('sucessoSenha').classList.add('hidden');
    }

    function fecharModalSenha() {
        document.getElementById('modalSenha').classList.add('hidden');
    }

    function selecionarCor(cor) {
        document.getElementById('corConta').value = cor;
        // Remover seleção anterior
        document.querySelectorAll('[onclick^="selecionarCor"]').forEach(btn => {
            btn.classList.remove('ring-4', 'ring-offset-2');
        });
        // Adicionar seleção atual
        event.target.classList.add('ring-4', 'ring-offset-2');
    }

    // Toggle entre campos de conta corrente e cartão
    function toggleTipoConta() {
        const tipoSelecionado = document.querySelector('input[name="tipo_conta"]:checked').value;
        const camposCorrente = document.getElementById('camposCorrente');
        const camposCartao = document.getElementById('camposCartao');

        if (tipoSelecionado === 'corrente') {
            camposCorrente.classList.remove('hidden');
            camposCartao.classList.add('hidden');
        } else {
            camposCorrente.classList.add('hidden');
            camposCartao.classList.remove('hidden');
        }
    }

    async function criarConta() {
        const nome = document.getElementById('nomeConta').value.trim();
        const tipoSelecionado = document.querySelector('input[name="tipo_conta"]:checked').value;
        const cor = document.getElementById('corConta').value;

        let dados = { nome, tipo_conta: tipoSelecionado, cor };

        if (tipoSelecionado === 'corrente') {
            const saldoStr = document.getElementById('saldoInicial').value.replace(',', '.');
            dados.saldo_atual = parseFloat(saldoStr) || 0;
        } else {
            const limiteStr = document.getElementById('limiteTotal').value.replace(',', '.');
            dados.limite_total = parseFloat(limiteStr) || 0;
            dados.dia_fechamento = parseInt(document.getElementById('diaFechamento').value) || 10;
            dados.dia_vencimento = parseInt(document.getElementById('diaVencimento').value) || 15;

            if (dados.limite_total <= 0) {
                document.getElementById('erroConta').textContent = 'Limite do cartão deve ser maior que zero';
                document.getElementById('erroConta').classList.remove('hidden');
                return;
            }
        }

        if (!nome) {
            document.getElementById('erroConta').textContent = 'Nome é obrigatório';
            document.getElementById('erroConta').classList.remove('hidden');
            return;
        }

        try {
            console.log('Enviando dados:', dados);

            const response = await fetch('/api/contas', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify(dados)
            });

            const result = await response.json();

            if (result.success) {
                document.getElementById('sucessoConta').textContent = result.message;
                document.getElementById('sucessoConta').classList.remove('hidden');
                document.getElementById('formConta').reset();
                toggleTipoConta(); // Reset visual
                carregarContas();
                carregarDados();
                atualizarResumo();
                setTimeout(() => {
                    document.getElementById('sucessoConta').classList.add('hidden');
                }, 3000);
            } else {
                document.getElementById('erroConta').textContent = result.error || 'Erro ao criar conta';
                document.getElementById('erroConta').classList.remove('hidden');
            }
        } catch (error) {
            console.error('Erro na requisição:', error);
            document.getElementById('erroConta').textContent = 'Erro ao criar conta: ' + error.message;
            document.getElementById('erroConta').classList.remove('hidden');
        }
    }

    async function editarConta(id) {
        console.log('Editar conta:', id);

        // Buscar dados da conta
        try {
            const response = await fetch('/api/contas');
            const contas = await response.json();
            const conta = contas.find(c => c.id === id);

            if (conta) {
                // Preencher formulário com dados da conta
                document.getElementById('nomeConta').value = conta.nome;
                document.getElementById('saldoInicial').value = conta.saldo_atual;
                document.getElementById('corConta').value = conta.cor;

                // Remover event listener anterior e adicionar novo
                const form = document.getElementById('formConta');
                const newForm = form.cloneNode(true);
                form.parentNode.replaceChild(newForm, form);

                // Adicionar event listener para atualização
                newForm.addEventListener('submit', async (e) => {
                    e.preventDefault();
                    await atualizarConta(id);
                });

                // Atualizar botão
                const btnCriar = newForm.querySelector('button[type="submit"]');
                btnCriar.textContent = 'Atualizar Conta';

                // Scroll para o formulário
                document.getElementById('nomeConta').scrollIntoView({ behavior: 'smooth' });
            }
        } catch (error) {
            console.error('Erro ao buscar dados da conta:', error);
        }
    }

    async function atualizarConta(id) {
        const nome = document.getElementById('nomeConta').value.trim();
        const saldoStr = document.getElementById('saldoInicial').value.replace(',', '.');
        const saldo = parseFloat(saldoStr) || 0;
        const cor = document.getElementById('corConta').value;

        try {
            const response = await fetch(`/api/contas/${id}`, {
                method: 'PUT',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ nome, saldo_atual: saldo, cor })
            });

            const result = await response.json();

            if (result.success) {
                // Resetar formulário e voltar ao modo de criação
                resetarFormularioContas();

                // Recarregar contas
                carregarContas(); // Atualizar lista no modal
                carregarDados(); // Atualizar resumo e dropdown de transações
                atualizarResumo();
            } else {
                alert('Erro ao atualizar conta: ' + result.error);
            }
        } catch (error) {
            console.error('Erro ao atualizar conta:', error);
            alert('Erro ao atualizar conta');
        }
    }

    function resetarFormularioContas() {
        // Resetar formulário
        document.getElementById('formConta').reset();

        // Restaurar event listener original
        const form = document.getElementById('formConta');
        const newForm = form.cloneNode(true);
        form.parentNode.replaceChild(newForm, form);

        // Adicionar event listener para criação
        newForm.addEventListener('submit', async (e) => {
            e.preventDefault();
            await criarConta();
        });

        // Restaurar botão
        const btnCriar = newForm.querySelector('button[type="submit"]');
        btnCriar.textContent = 'Adicionar Conta';

        // Limpar mensagens de erro/sucesso
        document.getElementById('erroConta').classList.add('hidden');
        document.getElementById('sucessoConta').classList.add('hidden');
    }

    async function deletarConta(id) {
        if (confirm('Tem certeza que deseja deletar esta conta?')) {
            try {
                await fetch(`/api/contas/${id}`, { method: 'DELETE' });
                carregarContas(); // Atualizar lista no modal
                carregarDados(); // Atualizar resumo e dropdown de transações
                atualizarResumo();
            } catch (error) {
                alert('Erro ao deletar conta');
            }
        }
    }

    async function carregarUsuarios() {
        try {
            const response = await fetch('/api/usuarios');
            const usuarios = await response.json();

            const container = document.getElementById('listaUsuarios');
            container.innerHTML = usuarios.map(user => `
            <div class="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                <div>
                    <span class="font-semibold text-slate-800">${user.username}</span>
                    <span class="text-sm text-slate-600 ml-2">${user.ativo ? '✅ Ativo' : '❌ Inativo'}</span>
                </div>
                <div class="flex gap-2">
                    <button onclick="toggleUsuario(${user.id})" class="px-3 py-1 ${user.ativo ? 'bg-red-600 hover:bg-red-700' : 'bg-green-600 hover:bg-green-700'} text-white rounded text-sm">
                        ${user.ativo ? 'Desativar' : 'Ativar'}
                    </button>
                    <button onclick="deletarUsuario(${user.id})" class="px-3 py-1 bg-red-600 hover:bg-red-700 text-white rounded text-sm">
                        🗑️
                    </button>
                </div>
            </div>
        `).join('');
        } catch (error) {
            console.error('Erro ao carregar usuários:', error);
        }
    }

    async function criarUsuario() {
        const username = document.getElementById('novoUsername').value.trim();
        const senha = document.getElementById('novaSenhaUsuario').value;

        if (!username || !senha) {
            document.getElementById('erroUsuario').textContent = 'Todos os campos são obrigatórios';
            document.getElementById('erroUsuario').classList.remove('hidden');
            return;
        }

        try {
            const response = await fetch('/api/usuarios', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, senha })
            });

            const result = await response.json();

            if (result.success) {
                document.getElementById('sucessoUsuario').textContent = 'Usuário criado com sucesso!';
                document.getElementById('sucessoUsuario').classList.remove('hidden');
                document.getElementById('formUsuario').reset();
                carregarUsuarios();
            } else {
                document.getElementById('erroUsuario').textContent = result.error || 'Erro ao criar usuário';
                document.getElementById('erroUsuario').classList.remove('hidden');
            }
        } catch (error) {
            document.getElementById('erroUsuario').textContent = 'Erro ao criar usuário';
            document.getElementById('erroUsuario').classList.remove('hidden');
        }
    }

    async function toggleUsuario(id) {
        try {
            await fetch(`/api/usuarios/${id}/toggle`, { method: 'POST' });
            carregarUsuarios();
        } catch (error) {
            alert('Erro ao alterar status do usuário');
        }
    }

    async function deletarUsuario(id) {
        if (confirm('Tem certeza que deseja deletar este usuário?')) {
            try {
                await fetch(`/api/usuarios/${id}`, { method: 'DELETE' });
                carregarUsuarios();
            } catch (error) {
                alert('Erro ao deletar usuário');
            }
        }
    }

    async function alterarSenha() {
        const senhaAtual = document.getElementById('senhaAtual').value;
        const novaSenha = document.getElementById('novaSenha').value;
        const confirmarSenha = document.getElementById('confirmarSenha').value;

        // Limpar mensagens anteriores
        document.getElementById('erroSenha').classList.add('hidden');
        document.getElementById('sucessoSenha').classList.add('hidden');

        if (!senhaAtual || !novaSenha || !confirmarSenha) {
            document.getElementById('erroSenha').textContent = 'Todos os campos são obrigatórios';
            document.getElementById('erroSenha').classList.remove('hidden');
            return;
        }

        if (novaSenha !== confirmarSenha) {
            document.getElementById('erroSenha').textContent = 'Nova senha e confirmação não coincidem';
            document.getElementById('erroSenha').classList.remove('hidden');
            return;
        }

        if (novaSenha.length < 6) {
            document.getElementById('erroSenha').textContent = 'Nova senha deve ter pelo menos 6 caracteres';
            document.getElementById('erroSenha').classList.remove('hidden');
            return;
        }

        try {
            const response = await fetch('/api/change-password', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    senha_atual: senhaAtual,
                    nova_senha: novaSenha,
                    confirmar_senha: confirmarSenha
                })
            });

            const result = await response.json();

            if (result.success) {
                document.getElementById('sucessoSenha').textContent = result.message;
                document.getElementById('sucessoSenha').classList.remove('hidden');
                document.getElementById('formSenha').reset();
                setTimeout(() => {
                    fecharModalSenha();
                }, 2000);
            } else {
                document.getElementById('erroSenha').textContent = result.error;
                document.getElementById('erroSenha').classList.remove('hidden');
            }
        } catch (error) {
            document.getElementById('erroSenha').textContent = 'Erro ao alterar senha';
            document.getElementById('erroSenha').classList.remove('hidden');
        }
    }

    // Submeter formulário
    document.getElementById('formTransacao').addEventListener('submit', async (e) => {
        e.preventDefault();

        const isParcelamento = document.getElementById('is_parcelamento').checked;
        const dados = {
            tipo: document.getElementById('tipo').value,
            descricao: document.getElementById('descricao').value.trim(),
            valor: parseFloat(document.getElementById('valor').value),
            categoria: document.getElementById('categoria').value,
            conta_id: parseInt(document.getElementById('conta').value),
            pago: document.getElementById('pago').checked,
            mes: parseInt(document.getElementById('mesTransacao').value),
            ano: parseInt(document.getElementById('anoTransacao').value),
            is_parcelamento: isParcelamento,
            total_parcelas: isParcelamento ? parseInt(document.getElementById('total_parcelas').value) : 1,
            valor_total: isParcelamento ? parseFloat(document.getElementById('valor_total').value) : parseFloat(document.getElementById('valor').value)
        };

        const res = await fetch('/api/transacoes', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(dados)
        });

        if (res.ok) {
            // Limpar formulário
            document.getElementById('formTransacao').reset();
            document.getElementById('mesTransacao').value = hoje.getMonth() + 1;
            document.getElementById('anoTransacao').value = hoje.getFullYear();
            document.getElementById('parcelamento_fields').classList.add('hidden');
            carregarDados();
            atualizarResumo();
        } else {
            alert('Erro ao adicionar transação!');
        }
    });

    // Event listener para formulário de contas
    document.getElementById('formConta').addEventListener('submit', async (e) => {
        try {
            e.preventDefault();
            await criarConta();
        } catch (error) {
            console.error('Erro no formulário de contas:', error);
        }
    });

    // Variáveis globais para gráficos
    let chartCategorias = null;
    let chartMensal = null;
    let chartTypeCategoria = 'pie';
    let chartTypeMensal = 'bar';

    // Função para alternar tipo de gráfico
    function toggleChartType(tipo) {
        if (tipo === 'categoria') {
            chartTypeCategoria = chartTypeCategoria === 'pie' ? 'doughnut' : 'pie';
            criarGraficoCategorias();
        } else if (tipo === 'mensal') {
            chartTypeMensal = chartTypeMensal === 'bar' ? 'line' : 'bar';
            criarGraficoMensal();
        }
    }

    // Função para criar gráfico de categorias
    async function criarGraficoCategorias() {
        const ctx = document.getElementById('chartCategorias').getContext('2d');

        // Destruir gráfico anterior se existir
        if (chartCategorias) {
            chartCategorias.destroy();
        }

        try {
            const mes = document.getElementById('mesSelect').value;
            const ano = document.getElementById('anoSelect').value;

            const response = await fetch(`/api/graficos/categorias?mes=${mes}&ano=${ano}`);
            const dados = await response.json();

            const cores = [
                '#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6',
                '#F97316', '#06B6D4', '#EC4899', '#84CC16', '#F43F5E'
            ];

            chartCategorias = new Chart(ctx, {
                type: chartTypeCategoria,
                data: {
                    labels: dados.labels,
                    datasets: [{
                        data: dados.values,
                        backgroundColor: cores.slice(0, dados.labels.length),
                        borderColor: cores.slice(0, dados.labels.length),
                        borderWidth: 2
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'bottom',
                            labels: {
                                padding: 20,
                                usePointStyle: true
                            }
                        },
                        tooltip: {
                            callbacks: {
                                label: function (context) {
                                    const valor = context.parsed;
                                    const total = context.dataset.data.reduce((a, b) => a + b, 0);
                                    const percentual = ((valor / total) * 100).toFixed(1);
                                    return `${context.label}: R$ ${valor.toFixed(2)} (${percentual}%)`;
                                }
                            }
                        }
                    }
                }
            });
        } catch (error) {
            console.error('Erro ao carregar gráfico de categorias:', error);
        }
    }

    // Função para carregar comparativo
    async function carregarComparativo() {
        try {
            const mes = document.getElementById('mesSelect').value;
            const ano = document.getElementById('anoSelect').value;

            const response = await fetch(`/api/graficos/comparativo?mes=${mes}&ano=${ano}`);
            const dados = await response.json();

            const container = document.getElementById('comparativoCards');

            // Calcular variações
            const variacaoReceitas = calcularVariacao(dados.atual.receitas, dados.anterior.receitas);
            const variacaoDespesas = calcularVariacao(dados.atual.despesas, dados.anterior.despesas);
            const variacaoEconomia = calcularVariacao(dados.atual.receitas - dados.atual.despesas, dados.anterior.receitas - dados.anterior.despesas);

            container.innerHTML = `
            <div class="bg-gradient-to-r from-green-50 to-green-100 rounded-lg p-6 border-2 border-green-200">
                <div class="flex items-center justify-between mb-4">
                    <h4 class="text-lg font-semibold text-green-800">💰 Receitas</h4>
                    <div class="flex items-center gap-2">
                        <span class="text-2xl">${variacaoReceitas.icone}</span>
                        <span class="text-sm font-medium ${variacaoReceitas.cor}">${variacaoReceitas.percentual}</span>
                    </div>
                </div>
                <div class="space-y-2">
                    <div class="flex justify-between items-center">
                        <span class="text-sm text-green-600">Este mês:</span>
                        <span class="font-bold text-green-700">${formatarMoeda(dados.atual.receitas)}</span>
                    </div>
                    <div class="flex justify-between items-center">
                        <span class="text-sm text-green-600">Mês anterior:</span>
                        <span class="font-medium text-green-600">${formatarMoeda(dados.anterior.receitas)}</span>
                    </div>
                    <div class="flex justify-between items-center pt-2 border-t border-green-200">
                        <span class="text-sm font-medium text-green-700">Diferença:</span>
                        <span class="font-bold ${variacaoReceitas.cor}">${variacaoReceitas.diferenca}</span>
                    </div>
                </div>
            </div>
            
            <div class="bg-gradient-to-r from-red-50 to-red-100 rounded-lg p-6 border-2 border-red-200">
                <div class="flex items-center justify-between mb-4">
                    <h4 class="text-lg font-semibold text-red-800">💸 Despesas</h4>
                    <div class="flex items-center gap-2">
                        <span class="text-2xl">${variacaoDespesas.icone}</span>
                        <span class="text-sm font-medium ${variacaoDespesas.cor}">${variacaoDespesas.percentual}</span>
                    </div>
                </div>
                <div class="space-y-2">
                    <div class="flex justify-between items-center">
                        <span class="text-sm text-red-600">Este mês:</span>
                        <span class="font-bold text-red-700">${formatarMoeda(dados.atual.despesas)}</span>
                    </div>
                    <div class="flex justify-between items-center">
                        <span class="text-sm text-red-600">Mês anterior:</span>
                        <span class="font-medium text-red-600">${formatarMoeda(dados.anterior.despesas)}</span>
                    </div>
                    <div class="flex justify-between items-center pt-2 border-t border-red-200">
                        <span class="text-sm font-medium text-red-700">Diferença:</span>
                        <span class="font-bold ${variacaoDespesas.cor}">${variacaoDespesas.diferenca}</span>
                    </div>
                </div>
            </div>
            
            <div class="bg-gradient-to-r from-blue-50 to-blue-100 rounded-lg p-6 border-2 border-blue-200">
                <div class="flex items-center justify-between mb-4">
                    <h4 class="text-lg font-semibold text-blue-800">📊 Economia</h4>
                    <div class="flex items-center gap-2">
                        <span class="text-2xl">${variacaoEconomia.icone}</span>
                        <span class="text-sm font-medium ${variacaoEconomia.cor}">${variacaoEconomia.percentual}</span>
                    </div>
                </div>
                <div class="space-y-2">
                    <div class="flex justify-between items-center">
                        <span class="text-sm text-blue-600">Este mês:</span>
                        <span class="font-bold text-blue-700">${formatarMoeda(dados.atual.receitas - dados.atual.despesas)}</span>
                    </div>
                    <div class="flex justify-between items-center">
                        <span class="text-sm text-blue-600">Mês anterior:</span>
                        <span class="font-medium text-blue-600">${formatarMoeda(dados.anterior.receitas - dados.anterior.despesas)}</span>
                    </div>
                    <div class="flex justify-between items-center pt-2 border-t border-blue-200">
                        <span class="text-sm font-medium text-blue-700">Diferença:</span>
                        <span class="font-bold ${variacaoEconomia.cor}">${variacaoEconomia.diferenca}</span>
                    </div>
                </div>
            </div>
        `;
        } catch (error) {
            console.error('Erro ao carregar comparativo:', error);
        }
    }

    // Função para calcular variação
    function calcularVariacao(atual, anterior) {
        if (anterior === 0) {
            return {
                percentual: 'N/A',
                diferenca: formatarMoeda(atual),
                icone: '📊',
                cor: 'text-gray-600'
            };
        }

        const variacao = ((atual - anterior) / anterior) * 100;
        const diferenca = atual - anterior;

        let icone, cor;
        if (variacao > 0) {
            icone = '📈';
            cor = 'text-green-600';
        } else if (variacao < 0) {
            icone = '📉';
            cor = 'text-red-600';
        } else {
            icone = '➡️';
            cor = 'text-gray-600';
        }

        return {
            percentual: `${variacao > 0 ? '+' : ''}${variacao.toFixed(1)}%`,
            diferenca: `${variacao > 0 ? '+' : ''}${formatarMoeda(diferenca)}`,
            icone,
            cor
        };
    }

    // Função para criar gráfico mensal
    async function criarGraficoMensal() {
        const ctx = document.getElementById('chartMensal').getContext('2d');

        // Destruir gráfico anterior se existir
        if (chartMensal) {
            chartMensal.destroy();
        }

        try {
            const ano = document.getElementById('anoSelect').value;

            const response = await fetch(`/api/graficos/mensal?ano=${ano}`);
            const dados = await response.json();

            chartMensal = new Chart(ctx, {
                type: chartTypeMensal,
                data: {
                    labels: dados.labels,
                    datasets: [
                        {
                            label: 'Receitas',
                            data: dados.receitas,
                            backgroundColor: 'rgba(16, 185, 129, 0.2)',
                            borderColor: '#10B981',
                            borderWidth: 2,
                            tension: 0.4
                        },
                        {
                            label: 'Despesas',
                            data: dados.despesas,
                            backgroundColor: 'rgba(239, 68, 68, 0.2)',
                            borderColor: '#EF4444',
                            borderWidth: 2,
                            tension: 0.4
                        }
                    ]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'top',
                            labels: {
                                padding: 20,
                                usePointStyle: true
                            }
                        },
                        tooltip: {
                            callbacks: {
                                label: function (context) {
                                    return `${context.dataset.label}: R$ ${context.parsed.y.toFixed(2)}`;
                                }
                            }
                        }
                    },
                    scales: {
                        y: {
                            beginAtZero: true,
                            ticks: {
                                callback: function (value) {
                                    return 'R$ ' + value.toFixed(2);
                                }
                            }
                        }
                    }
                }
            });
        } catch (error) {
            console.error('Erro ao carregar gráfico mensal:', error);
        }
    }

    // Funções do modal de metas
    function abrirModalMetas() {
        document.getElementById('modalMetas').classList.remove('hidden');
        document.getElementById('formMeta').reset();
        document.getElementById('erroMeta').classList.add('hidden');
        document.getElementById('sucessoMeta').classList.add('hidden');
        carregarListaMetas();
    }

    function fecharModalMetas() {
        document.getElementById('modalMetas').classList.add('hidden');
    }

    // Função para carregar metas
    async function carregarMetas() {
        try {
            const response = await fetch('/api/metas');
            const metas = await response.json();

            const container = document.getElementById('metasContainer');

            if (metas.length === 0) {
                container.innerHTML = `
                <div class="col-span-full text-center py-8">
                    <div class="text-6xl mb-4">🎯</div>
                    <h3 class="text-lg font-semibold text-slate-600 mb-2">Nenhuma meta criada</h3>
                    <p class="text-slate-500 mb-4">Crie sua primeira meta de economia!</p>
                    <button onclick="abrirModalMetas()" class="px-4 py-2 bg-purple-600 text-white rounded-lg hover:bg-purple-700 transition-colors">
                        ➕ Criar Meta
                    </button>
                </div>
            `;
                return;
            }

            container.innerHTML = metas.map(meta => {
                const progresso = (meta.valor_atual / meta.valor_alvo) * 100;
                const diasRestantes = Math.ceil((new Date(meta.data_limite) - new Date()) / (1000 * 60 * 60 * 24));
                const status = progresso >= 100 ? 'concluida' : diasRestantes < 0 ? 'atrasada' : 'ativa';

                let statusClass, statusIcon, statusText;
                if (status === 'concluida') {
                    statusClass = 'bg-green-100 border-green-300';
                    statusIcon = '🎉';
                    statusText = 'Concluída';
                } else if (status === 'atrasada') {
                    statusClass = 'bg-red-100 border-red-300';
                    statusIcon = '⚠️';
                    statusText = 'Atrasada';
                } else {
                    statusClass = 'bg-blue-100 border-blue-300';
                    statusIcon = '🎯';
                    statusText = 'Ativa';
                }

                return `
                <div class="bg-white rounded-lg shadow-md p-6 border-2 ${statusClass} hover:shadow-lg transition-shadow">
                    <div class="flex items-start justify-between mb-4">
                        <div class="flex-1">
                            <h4 class="text-lg font-semibold text-slate-800 mb-1">${meta.nome}</h4>
                            <p class="text-sm text-slate-600">${meta.categoria}</p>
                        </div>
                        <div class="flex items-center gap-2">
                            <span class="text-2xl">${statusIcon}</span>
                            <span class="text-xs px-2 py-1 bg-white rounded-full text-slate-600">${statusText}</span>
                        </div>
                    </div>
                    
                    <div class="mb-4">
                        <div class="flex justify-between text-sm text-slate-600 mb-2">
                            <span>Progresso</span>
                            <span>${progresso.toFixed(1)}%</span>
                        </div>
                        <div class="w-full bg-slate-200 rounded-full h-3">
                            <div class="bg-gradient-to-r from-purple-500 to-purple-600 h-3 rounded-full transition-all duration-300" 
                                 style="width: ${Math.min(progresso, 100)}%"></div>
                        </div>
                    </div>
                    
                    <div class="space-y-2 text-sm">
                        <div class="flex justify-between">
                            <span class="text-slate-600">Valor atual:</span>
                            <span class="font-semibold text-slate-800">${formatarMoeda(meta.valor_atual)}</span>
                        </div>
                        <div class="flex justify-between">
                            <span class="text-slate-600">Valor alvo:</span>
                            <span class="font-semibold text-slate-800">${formatarMoeda(meta.valor_alvo)}</span>
                        </div>
                        <div class="flex justify-between">
                            <span class="text-slate-600">Restante:</span>
                            <span class="font-semibold text-purple-600">${formatarMoeda(meta.valor_alvo - meta.valor_atual)}</span>
                        </div>
                        <div class="flex justify-between">
                            <span class="text-slate-600">Data limite:</span>
                            <span class="font-medium text-slate-800">${new Date(meta.data_limite).toLocaleDateString('pt-BR')}</span>
                        </div>
                        ${diasRestantes > 0 ? `
                            <div class="flex justify-between">
                                <span class="text-slate-600">Dias restantes:</span>
                                <span class="font-medium text-blue-600">${diasRestantes} dias</span>
                            </div>
                        ` : ''}
                    </div>
                    
                    <div class="flex gap-2 mt-4">
                        <button onclick="editarMeta(${meta.id})" class="flex-1 px-3 py-2 bg-blue-600 hover:bg-blue-700 text-white rounded text-sm">
                            ✏️ Editar
                        </button>
                        <button onclick="deletarMeta(${meta.id})" class="px-3 py-2 bg-red-600 hover:bg-red-700 text-white rounded text-sm">
                            🗑️
                        </button>
                    </div>
                </div>
            `;
            }).join('');
        } catch (error) {
            console.error('Erro ao carregar metas:', error);
        }
    }

    // Função para carregar lista de metas no modal
    async function carregarListaMetas() {
        try {
            const response = await fetch('/api/metas');
            const metas = await response.json();

            const container = document.getElementById('listaMetas');
            container.innerHTML = metas.map(meta => `
            <div class="flex items-center justify-between p-3 bg-slate-50 rounded-lg">
                <div class="flex-1">
                    <span class="font-semibold text-slate-800">${meta.nome}</span>
                    <span class="text-sm text-slate-600 ml-2">${formatarMoeda(meta.valor_atual)} / ${formatarMoeda(meta.valor_alvo)}</span>
                </div>
                <div class="flex gap-2">
                    <button onclick="editarMeta(${meta.id})" class="px-3 py-1 bg-blue-600 hover:bg-blue-700 text-white rounded text-sm">
                        ✏️
                    </button>
                    <button onclick="deletarMeta(${meta.id})" class="px-3 py-1 bg-red-600 hover:bg-red-700 text-white rounded text-sm">
                        🗑️
                    </button>
                </div>
            </div>
        `).join('');
        } catch (error) {
            console.error('Erro ao carregar lista de metas:', error);
        }
    }

    // Função para criar meta
    async function criarMeta() {
        const nome = document.getElementById('nomeMeta').value.trim();
        const valorAlvo = parseFloat(document.getElementById('valorAlvo').value);
        const dataLimite = document.getElementById('dataLimite').value;
        const categoria = document.getElementById('categoriaMeta').value;
        const descricao = document.getElementById('descricaoMeta').value.trim();

        if (!nome || !valorAlvo || !dataLimite) {
            document.getElementById('erroMeta').textContent = 'Nome, valor alvo e data limite são obrigatórios';
            document.getElementById('erroMeta').classList.remove('hidden');
            return;
        }

        if (valorAlvo <= 0) {
            document.getElementById('erroMeta').textContent = 'Valor alvo deve ser maior que zero';
            document.getElementById('erroMeta').classList.remove('hidden');
            return;
        }

        try {
            const response = await fetch('/api/metas', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({
                    nome,
                    valor_alvo: valorAlvo,
                    data_limite: dataLimite,
                    categoria,
                    descricao
                })
            });

            const result = await response.json();

            if (result.success) {
                document.getElementById('sucessoMeta').textContent = 'Meta criada com sucesso!';
                document.getElementById('sucessoMeta').classList.remove('hidden');
                document.getElementById('formMeta').reset();
                carregarListaMetas();
                carregarMetas();
            } else {
                document.getElementById('erroMeta').textContent = result.error || 'Erro ao criar meta';
                document.getElementById('erroMeta').classList.remove('hidden');
            }
        } catch (error) {
            document.getElementById('erroMeta').textContent = 'Erro ao criar meta';
            document.getElementById('erroMeta').classList.remove('hidden');
        }
    }

    // Event listener para formulário de metas
    document.getElementById('formMeta').addEventListener('submit', async (e) => {
        try {
            e.preventDefault();
            await criarMeta();
        } catch (error) {
            console.error('Erro no formulário de metas:', error);
        }
    });

    // Tratamento global de erros
    window.addEventListener('error', (event) => {
        console.error('Erro global:', event.error);
    });

    window.addEventListener('unhandledrejection', (event) => {
        console.error('Promise rejeitada:', event.reason);
    });

    // Carregar nome do usuário
    async function carregarNomeUsuario() {
        try {
            const response = await fetch('/api/user-info');
            if (response.ok) {
                const data = await response.json();
                document.getElementById('usernameDisplay').textContent = data.username;

                // Mostrar botão admin apenas para admin
                if (data.username === 'admin') {
                    document.getElementById('btnAdmin').classList.remove('hidden');
                }
            }
        } catch (error) {
            console.error('Erro ao carregar nome do usuário:', error);
        }
    }

    // ===== FUNÇÕES BÁSICAS =====

    // Função para atualizar resumo quando houver mudanças
    function atualizarResumo() {
        // Se estivermos na aba de resumo, recarregar
        if (document.getElementById('content-resumo').classList.contains('active')) {
            carregarResumo();
        }
    }

    // ===== FUNÇÕES DO SISTEMA DE ABAS =====

    // Função para trocar de aba
    function switchTab(tabName) {
        // Remover active de todos os botões e conteúdos
        document.querySelectorAll('.tab-button').forEach(btn => {
            btn.classList.remove('active');
        });
        document.querySelectorAll('.tab-content').forEach(content => {
            content.classList.remove('active');
        });

        // Adicionar active no botão e conteúdo selecionado
        document.getElementById(`tab-${tabName}`).classList.add('active');
        document.getElementById(`content-${tabName}`).classList.add('active');

        // Carregar dados específicos da aba
        if (tabName === 'resumo') {
            carregarResumo();
        } else if (tabName === 'investimentos') {
            carregarInvestimentos();
        } else if (tabName === 'relatorios') {
            carregarComparativo();
            criarGraficoCategorias();
            criarGraficoMensal();
            carregarMetas();
        }
    }

    // Função para carregar dados do resumo
    async function carregarResumo() {
        try {
            const res = await fetch('/api/resumo');
            const resumo = await res.json();

            // Atualizar cards do resumo
            document.getElementById('resumo-totalReceitas').textContent = formatarMoeda(resumo.receitas);
            document.getElementById('resumo-totalDespesas').textContent = formatarMoeda(resumo.despesas);
            document.getElementById('resumo-totalEconomia').textContent = formatarMoeda(resumo.economia);
            document.getElementById('resumo-saldoAtual').textContent = formatarMoeda(resumo.saldo);

            // Dashboard de contas (resumido)
            const containerResumo = document.getElementById('resumo-dashboardContas');
            if (resumo.contas && resumo.contas.length > 0) {
                containerResumo.innerHTML = resumo.contas.slice(0, 4).map(conta => `
                <div class="bg-white p-4 rounded-lg border-2 shadow-sm hover:shadow-md transition-shadow">
                    <div class="flex items-center justify-between mb-2">
                        <h4 class="font-semibold text-slate-800 text-sm">${conta.nome}</h4>
                        <div class="w-3 h-3 rounded-full" style="background-color: ${conta.cor}"></div>
                    </div>
                    <p class="text-xl font-bold ${conta.saldo_atual >= 0 ? 'text-green-600' : 'text-red-600'}">
                        ${formatarMoeda(conta.saldo_atual)}
                    </p>
                </div>
            `).join('');
            }

            // Últimas 5 transações
            const resTransacoes = await fetch('/api/transacoes');
            const transacoes = await resTransacoes.json();
            const ultimas = transacoes.slice(0, 5);

            const containerTransacoes = document.getElementById('resumo-ultimasTransacoes');
            if (ultimas.length > 0) {
                containerTransacoes.innerHTML = ultimas.map(t => `
                <div class="flex items-center justify-between p-3 rounded-lg ${t.tipo === 'receita' ? 'bg-green-50' : 'bg-red-50'} border">
                    <div class="flex-1">
                        <span class="font-semibold text-slate-800 text-sm">${t.descricao}</span>
                        <span class="text-xs px-2 py-1 bg-slate-200 text-slate-700 rounded-full ml-2">${t.categoria}</span>
                    </div>
                    <span class="font-bold ${t.tipo === 'receita' ? 'text-green-700' : 'text-red-700'}">
                        ${formatarMoeda(t.valor)}
                    </span>
                </div>
            `).join('');
            } else {
                containerTransacoes.innerHTML = '<p class="text-slate-400 text-center py-4">Nenhuma transação</p>';
            }

            // Gráfico de categorias (resumo)
            criarGraficoResumo();
        } catch (error) {
            console.error('Erro ao carregar resumo:', error);
        }
    }

    // Criar gráfico do resumo
    let chartResumo = null;
    async function criarGraficoResumo() {
        const ctx = document.getElementById('resumo-chartCategorias');
        if (!ctx) return;

        if (chartResumo) {
            chartResumo.destroy();
        }

        try {
            const mes = new Date().getMonth() + 1;
            const ano = new Date().getFullYear();

            const response = await fetch(`/api/graficos/categorias?mes=${mes}&ano=${ano}`);
            const dados = await response.json();

            const cores = [
                '#3B82F6', '#10B981', '#F59E0B', '#EF4444', '#8B5CF6',
                '#F97316', '#06B6D4', '#EC4899', '#84CC16', '#F43F5E'
            ];

            chartResumo = new Chart(ctx.getContext('2d'), {
                type: 'pie',
                data: {
                    labels: dados.labels,
                    datasets: [{
                        data: dados.values,
                        backgroundColor: cores.slice(0, dados.labels.length),
                        borderColor: cores.slice(0, dados.labels.length),
                        borderWidth: 2
                    }]
                },
                options: {
                    responsive: true,
                    maintainAspectRatio: false,
                    plugins: {
                        legend: {
                            position: 'bottom',
                            labels: {
                                padding: 15,
                                usePointStyle: true,
                                font: { size: 11 }
                            }
                        },
                        tooltip: {
                            callbacks: {
                                label: function (context) {
                                    const valor = context.parsed;
                                    const total = context.dataset.data.reduce((a, b) => a + b, 0);
                                    const percentual = ((valor / total) * 100).toFixed(1);
                                    return `${context.label}: R$ ${valor.toFixed(2)} (${percentual}%)`;
                                }
                            }
                        }
                    }
                }
            });
        } catch (error) {
            console.error('Erro ao carregar gráfico de categorias:', error);
        }
    }

    // ===== FIM DAS FUNÇÕES DE ABAS =====

    // Carregar dados ao iniciar (assumindo que usuário está logado)
    // Carregar aba inicial (resumo)
    carregarResumo();

    // Carregar dados da aba de contas
    carregarDados();
    carregarNomeUsuario();

    // Garantir que as contas sejam carregadas no dropdown de transações
    setTimeout(() => {
        carregarContas();
    }, 100);

    // ============ INVESTIMENTOS ============

    async function carregarInvestimentos() {
        const [resResumo, resLista] = await Promise.all([
            fetch('/api/investimentos/resumo'),
            fetch('/api/investimentos')
        ]);

        const resumo = await resResumo.json();
        const lista = await resLista.json();

        // Cards resumo
        document.getElementById('inv-totalInvestido').textContent = formatarMoeda(resumo.total_investido);
        document.getElementById('inv-totalAtual').textContent = formatarMoeda(resumo.total_atual);
        document.getElementById('inv-rendimento').textContent = formatarMoeda(resumo.rendimento);
        document.getElementById('inv-percentual').textContent = resumo.percentual.toFixed(2) + '%';

        // Lista
        const container = document.getElementById('listaInvestimentos');
        if (lista.length === 0) {
            container.innerHTML = '<p class="text-center text-slate-400 py-8">Nenhum investimento cadastrado</p>';
            return;
        }

        container.innerHTML = lista.map(inv => `
        <div class="bg-white rounded-lg shadow-lg p-6 border-2 hover:shadow-xl transition-shadow">
            <div class="flex justify-between items-start mb-4">
                <div>
                    <h4 class="text-lg font-bold text-slate-800">${inv.nome}</h4>
                    <p class="text-sm text-slate-600">${getTipoLabel(inv.tipo)}</p>
                    ${inv.instituicao ? `<p class="text-xs text-slate-500">${inv.instituicao}</p>` : ''}
                </div>
                <div class="flex gap-2">
                    <button onclick="deletarInvestimento(${inv.id})" class="px-3 py-1 bg-red-600 text-white rounded text-sm hover:bg-red-700">
                        🗑️
                    </button>
                </div>
            </div>
            <div class="grid grid-cols-3 gap-4 text-sm">
                <div>
                    <p class="text-slate-600">Investido</p>
                    <p class="font-bold text-slate-800">${formatarMoeda(inv.valor_investido)}</p>
                </div>
                <div>
                    <p class="text-slate-600">Atual</p>
                    <p class="font-bold text-blue-600">${formatarMoeda(inv.valor_atual)}</p>
                </div>
                <div>
                    <p class="text-slate-600">Rendimento</p>
                    <p class="font-bold ${inv.rendimento >= 0 ? 'text-green-600' : 'text-red-600'}">
                        ${formatarMoeda(inv.rendimento)} <span class="text-xs">(${inv.percentual.toFixed(2)}%)</span>
                    </p>
                </div>
            </div>
            ${inv.observacoes ? `<p class="text-xs text-slate-500 mt-3 pt-3 border-t">${inv.observacoes}</p>` : ''}
        </div>
    `).join('');
    }

    function getTipoLabel(tipo) {
        const tipos = {
            'renda_fixa': '🏦 Renda Fixa',
            'acoes': '📈 Ações',
            'fundos': '🏠 Fundos Imobiliários',
            'cripto': '₿ Criptomoedas'
        };
        return tipos[tipo] || tipo;
    }

    // Form submit
    document.getElementById('formInvestimento').addEventListener('submit', async (e) => {
        e.preventDefault();

        const dados = {
            nome: document.getElementById('inv-nome').value,
            tipo: document.getElementById('inv-tipo').value,
            valor_investido: parseFloat(document.getElementById('inv-valorInvestido').value),
            valor_atual: parseFloat(document.getElementById('inv-valorAtual').value),
            data_investimento: document.getElementById('inv-data').value,
            instituicao: document.getElementById('inv-instituicao').value || null,
            observacoes: document.getElementById('inv-obs').value || null
        };

        const res = await fetch('/api/investimentos', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(dados)
        });

        if (res.ok) {
            document.getElementById('formInvestimento').reset();
            carregarInvestimentos();
            alert('✅ Investimento adicionado!');
        } else {
            alert('❌ Erro ao adicionar');
        }
    });

    async function deletarInvestimento(id) {
        if (confirm('🗑️ Deletar este investimento?')) {
            await fetch(`/api/investimentos/${id}`, { method: 'DELETE' });
            carregarInvestimentos();
        }
    }
