# Gerenciador de Tarefas (To-Do List)

Aplicação de terminal (CLI) e interface web (Flask) mobile-first com SQLite para gerenciar tarefas.

## Visão Geral (recursos)
- Tarefas com prioridade, categoria, vencimento e conclusão com data.
- Interface web responsiva, menu "hambúrguer" no mobile e seletor de temas dinâmico.
- Autenticação com usuários e grupos (Admin, Editor, Visualizador) e permissões.
- Dashboard com métricas e gráficos (Chart.js) que reagem ao tema: pendentes, concluídas, categorias, prioridades, Top usuário (quem mais conclui), Top criador e Top 5 criadores.
- Automação de tarefas recorrentes com periodicidade e vencimento automático.
- API JSON com token.
- Temas aplicados a toda UI: botões, badges, gráficos, menus e componentes seguem as cores selecionadas.

## Requisitos
- Python 3.10+ (recomendado 3.11)
- Windows PowerShell (comandos abaixo)

## Instalação (Windows/PowerShell)
No diretório do projeto (`to-do-lst`):

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Se você ainda não gerou o `requirements.txt` a partir do seu ambiente local:
```powershell
python -m pip freeze | Out-File -FilePath requirements.txt -Encoding utf8
```

## Banco de Dados
- O arquivo `tarefas.db` é criado automaticamente ao lado do código na primeira execução.
- Tabela `tarefas` (campos principais):
  - `id`, `titulo`, `descricao`, `prioridade` (baixa|media|alta), `concluida` (0/1)
  - `data_criacao`, `categoria`, `data_vencimento`, `data_conclusao`
  - Atribuições: `concluida_por` (usuário que concluiu), `criada_por` (criador)

## Executar – Servidor Web (Flask)
```powershell
python .\app.py
```
Abra no navegador: `http://localhost:5000/`.

Login padrão: usuário `admin`, senha `admin` (criado automaticamente). Após login, você é redirecionado para o Dashboard.

### Modo simultâneo (Web + CLI)
Para rodar a interface web e ter acesso ao CLI ao mesmo tempo, use o script:
```powershell
.\scripts\run-all.ps1
```
Ou no VS Code: **Terminal > Run Task... > Run All (app + cli)** (composite task definida em `.vscode/tasks.json`).

Isso abre duas janelas PowerShell: uma executa `app.py` (servidor web) e outra fornece um shell com o ambiente Python ativado para usar `todo.py`.

### Temas (Seletor no menu)
- **Padrão**: gradiente `#32CD32 → #02E7E7`
- **Escuro**: `#000000 → #A9A9A9`
- **Rose**: `#FF1493 → #FFC0CB`
- **Claro**: `#F5F5F5 → #FFFFFF`

A seleção fica salva no navegador (localStorage). **Todos os componentes** respondem ao tema selecionado:
- Botões, links, menus (desktop e mobile)
- Badges de grupo, status, prioridade e categoria
- Gráficos do dashboard (cores de barras, grid, eixos, tooltips)
- Painéis de filtros, cards, paginação e rodapé
O tema é aplicado instantaneamente via CSS variables; os gráficos Chart.js atualizam cores ao trocar o tema sem necessidade de recarregar a página.

### Usuários e Permissões
- Grupos padrão: Admin (todas permissões), Editor (criar/editar/excluir tarefas), Visualizador (somente leitura + alterar senha).
- Admin pode gerenciar usuários e alterar o grupo de outros usuários pela interface “Usuários”.

### Automação
- Crie regras recorrentes (título, periodicidade em dias, categoria, prioridade e offset para vencimento).
- A tela “Automação” permite listar, ativar/desativar e executar as automações manualmente.

## CLI – Uso Rápido
```powershell
# Adicionar tarefas
python .\todo.py add "Estudar SQL" -d "Revisar SELECT/JOIN" -p alta -c Estudos -v 2025-11-30
python .\todo.py add "Pagar conta" -p 2 -c Pessoal -v 2025-11-20

# Listar
python .\todo.py list
python .\todo.py list -p alta -s pendente
python .\todo.py list --atrasadas

# Concluir / Excluir
python .\todo.py done 1 2
python .\todo.py delete 2

# Relatório
python .\todo.py report -i 2025-11-01 -f 2025-11-30
```

## API JSON
- Cabeçalho obrigatório: `X-API-Token: <token>` (padrão `devtoken`; personalize com `APP_TOKEN`).
- Endpoints principais:
  - `GET /api/tasks` – filtros: `prioridade`, `status`, `categoria`, `atrasadas=1`, `page`, `per_page`
  - `POST /api/tasks` – cria tarefa (JSON: `titulo`, opcional `descricao`, `prioridade`, `categoria`, `data_vencimento`)
  - `PUT /api/tasks/<id>` – edita (qualquer campo acima)
  - `POST /api/tasks/<id>/done` – conclui
  - `DELETE /api/tasks/<id>` – exclui
  - Exportação: `GET /api/tasks/export.json` e `GET /api/tasks/export.csv`

Exemplos:
```powershell
curl -H "X-API-Token: devtoken" http://localhost:5000/api/tasks
curl -X POST http://localhost:5000/api/tasks -H "Content-Type: application/json" -H "X-API-Token: devtoken" -d '{"titulo":"Teste API","prioridade":"alta"}'
curl -H "X-API-Token: devtoken" http://localhost:5000/api/tasks/export.csv -o tarefas.csv
```

## Dicas
- Prioridade aceita `1/2/3` ou `baixa/media/alta` (case-insensitive).
- Datas aceitas `AAAA-MM-DD` ou `DD/MM/AAAA` (salvas como `AAAA-MM-DD`).
- Variáveis opcionais: `APP_SECRET` (sessão), `APP_TOKEN` (token API).
- Paginação HTML: parâmetros `page` e `per_page` na página inicial.
- Indicadores na listagem: `✔` concluída, `⚠` atrasada, `·` pendente.

## Entrega
- Envie `todo.py`, `app.py`, `requirements.txt` e o `tarefas.db` (gerado após primeira execução).
