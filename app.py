from flask import Flask, render_template, request, redirect, url_for, jsonify, abort, session, flash, make_response
from functools import wraps
import os
import csv
import io
import todo  # reutiliza funções existentes
import auth  # novo módulo de autenticação
import automacao  # módulo de automação e dashboard

app = Flask(__name__)
app.secret_key = os.getenv('APP_SECRET', 'dev-secret-key')

APP_TOKEN = os.getenv('APP_TOKEN', 'devtoken')

# Inicializar tabelas de usuários e seed
auth.init_user_tables()
auth.seed_initial_data()
automacao.init_automacao_tables()

def api_token_valid(req) -> bool:
    return req.headers.get('X-API-Token') == APP_TOKEN

def login_required(f):
    @wraps(f)
    def wrapper(*args, **kwargs):
        if not session.get('user_id'):
            return redirect(url_for('login', next=request.path))
        return f(*args, **kwargs)
    return wrapper

def permission_required(permission: str):
    def decorator(f):
        @wraps(f)
        def wrapper(*args, **kwargs):
            user_id = session.get('user_id')
            if not user_id:
                return redirect(url_for('login', next=request.path))
            user = auth.get_user_by_id(user_id)
            if not user or not user['permissoes'].get(permission, False):
                flash('Você não tem permissão para esta ação.', 'err')
                return redirect(url_for('index'))
            return f(*args, **kwargs)
        return wrapper
    return decorator

# -------------------- HTML Views --------------------

@app.route('/')
@login_required
def index():
    prioridade = request.args.get('prioridade')
    status = request.args.get('status')
    categoria = request.args.get('categoria')
    atrasadas = request.args.get('atrasadas') == '1'
    try:
        page = int(request.args.get('page', '1'))
        per_page = int(request.args.get('per_page', '10'))
    except ValueError:
        page, per_page = 1, 10
    if page < 1:
        page = 1
    if per_page < 1 or per_page > 100:
        per_page = 10
    offset = (page - 1) * per_page
    rows = todo.listar_tarefas(prioridade, status, categoria, atrasadas, limit=per_page, offset=offset)
    # Pré-carrega total para decidir se há próxima página (simplificado)
    have_next = len(rows) == per_page and len(todo.listar_tarefas(prioridade, status, categoria, atrasadas, limit=1, offset=offset + per_page)) == 1
    from datetime import date
    return render_template('index.html', rows=rows, page=page, per_page=per_page, have_next=have_next, prioridade=prioridade, status=status, categoria=categoria, atrasadas=atrasadas, hoje=date.today().isoformat())
@app.get('/tasks/<int:task_id>/edit')
@login_required
def edit_task(task_id: int):
    rows = todo.listar_tarefas(None, None, None, False)
    target = next((r for r in rows if r[0] == task_id), None)
    if not target:
        abort(404)
    return render_template('edit.html', task=target)

@app.post('/tasks/<int:task_id>/edit')
@login_required
@permission_required('editar_tarefa')
def update_task(task_id: int):
    titulo = request.form.get('titulo')
    if not titulo:
        flash('Título obrigatório', 'err')
        return redirect(url_for('edit_task', task_id=task_id))
    descricao = request.form.get('descricao')
    prioridade = request.form.get('prioridade')
    categoria = request.form.get('categoria')
    concluida = 1 if request.form.get('concluida') else 0
    vencimento_raw = request.form.get('vencimento') or None
    vencimento = None
    if vencimento_raw:
        try:
            vencimento = todo.parse_data(vencimento_raw)
        except Exception:
            flash('Data inválida', 'err')
            return redirect(url_for('edit_task', task_id=task_id))
    # Atualiza usando SQL direto
    import sqlite3
    con = todo.connect_db()
    try:
        cur = con.cursor()
        if concluida and not request.form.get('_was_done'):
            # Marcar data de conclusão se estiver concluindo agora
            cur.execute("UPDATE tarefas SET titulo=?, descricao=?, prioridade=?, categoria=?, data_vencimento=?, concluida=?, data_conclusao=datetime('now'), concluida_por=? WHERE id=?", (titulo, descricao, todo.parse_prioridade(prioridade) if prioridade else 'media', categoria, vencimento, concluida, session.get('user_id'), task_id))
        else:
            cur.execute("UPDATE tarefas SET titulo=?, descricao=?, prioridade=?, categoria=?, data_vencimento=?, concluida=? WHERE id=?", (titulo, descricao, todo.parse_prioridade(prioridade) if prioridade else 'media', categoria, vencimento, concluida, task_id))
        con.commit()
        if cur.rowcount == 0:
            abort(404)
    finally:
        con.close()
    flash('Tarefa atualizada.', 'ok')
    return redirect(url_for('index'))

@app.route('/tasks/new', methods=['GET'])
@login_required
def new_task():
    return render_template('new.html')

@app.route('/tasks', methods=['POST'])
@login_required
@permission_required('criar_tarefa')
def create_task():
    titulo = request.form.get('titulo')
    if not titulo:
        return render_template('new.html', error='Título é obrigatório'), 400
    descricao = request.form.get('descricao')
    prioridade = request.form.get('prioridade')
    categoria = request.form.get('categoria')
    vencimento = request.form.get('vencimento') or None
    if vencimento:
        try:
            vencimento = todo.parse_data(vencimento)
        except Exception:
            return render_template('new.html', error='Data de vencimento inválida'), 400
    todo.add_tarefa(titulo, descricao, prioridade, categoria, vencimento, session.get('user_id'))
    return redirect(url_for('index'))

@app.post('/tasks/<int:task_id>/done')
@login_required
def html_done(task_id: int):
    ok = todo.concluir_tarefa(task_id, session.get('user_id'))
    if not ok:
        abort(404)
    return redirect(url_for('index'))

@app.post('/tasks/<int:task_id>/delete')
@login_required
@permission_required('excluir_tarefa')
def html_delete(task_id: int):
    ok = todo.excluir_tarefa(task_id)
    if not ok:
        abort(404)
    return redirect(url_for('index'))

@app.route('/report')
@login_required
def report():
    inicio = request.args.get('inicio')
    fim = request.args.get('fim')
    rows = todo.relatorio_concluidas(inicio, fim)
    return render_template('report.html', rows=rows, inicio=inicio, fim=fim)

@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        user = auth.authenticate_user(username, password)
        if user:
            session['user_id'] = user['id']
            session['username'] = user['username']
            session['permissoes'] = user['permissoes']
            flash('Login efetuado.', 'ok')
            nxt = request.args.get('next') or url_for('dashboard')
            return redirect(nxt)
        flash('Credenciais inválidas.', 'err')
    return render_template('login.html')

@app.route('/logout')
def logout():
    session.clear()
    flash('Logout realizado.', 'ok')
    return redirect(url_for('login'))

# -------------------- JSON API --------------------

@app.get('/api/tasks')
def api_tasks_list():
    if not api_token_valid(request):
        return jsonify({'error': 'invalid token'}), 401
    prioridade = request.args.get('prioridade')
    status = request.args.get('status')
    categoria = request.args.get('categoria')
    atrasadas = request.args.get('atrasadas') == '1'
    try:
        page = int(request.args.get('page', '1'))
        per_page = int(request.args.get('per_page', '20'))
    except ValueError:
        page, per_page = 1, 20
    if page < 1:
        page = 1
    if per_page < 1 or per_page > 200:
        per_page = 20
    offset = (page - 1) * per_page
    rows = todo.listar_tarefas(prioridade, status, categoria, atrasadas, limit=per_page, offset=offset)
    have_next = len(rows) == per_page and len(todo.listar_tarefas(prioridade, status, categoria, atrasadas, limit=1, offset=offset + per_page)) == 1
    data = []
    for (id_, titulo, desc, prio, concl, criacao, cat, venc, concl_data) in rows:
        data.append({
            'id': id_,
            'titulo': titulo,
            'descricao': desc,
            'prioridade': prio,
            'concluida': bool(concl),
            'data_criacao': criacao,
            'categoria': cat,
            'data_vencimento': venc,
            'data_conclusao': concl_data,
        })
    return jsonify(data)

@app.post('/api/tasks')
def api_tasks_create():
    if not api_token_valid(request):
        return jsonify({'error': 'invalid token'}), 401
    payload = request.get_json(force=True, silent=True) or {}
    titulo = payload.get('titulo')
    if not titulo:
        return jsonify({'error': 'titulo obrigatório'}), 400
    descricao = payload.get('descricao')
    prioridade = payload.get('prioridade')
    categoria = payload.get('categoria')
    vencimento = payload.get('data_vencimento')
    if vencimento:
        try:
            vencimento = todo.parse_data(vencimento)
        except Exception:
            return jsonify({'error': 'data_vencimento inválida'}), 400
    new_id = todo.add_tarefa(titulo, descricao, prioridade, categoria, vencimento)
    return jsonify({'id': new_id}), 201

@app.put('/api/tasks/<int:task_id>')
def api_tasks_update(task_id: int):
    if not api_token_valid(request):
        return jsonify({'error': 'invalid token'}), 401
    payload = request.get_json(force=True, silent=True) or {}
    import sqlite3
    con = todo.connect_db()
    try:
        cur = con.cursor()
        # Build dynamic update set
        fields = []
        params = []
        if 'titulo' in payload:
            fields.append('titulo=?'); params.append(payload['titulo'])
        if 'descricao' in payload:
            fields.append('descricao=?'); params.append(payload['descricao'])
        if 'prioridade' in payload:
            try:
                prio = todo.parse_prioridade(payload['prioridade'])
            except Exception:
                return jsonify({'error': 'prioridade inválida'}), 400
            fields.append('prioridade=?'); params.append(prio)
        if 'categoria' in payload:
            fields.append('categoria=?'); params.append(payload['categoria'])
        if 'data_vencimento' in payload:
            dv = payload['data_vencimento']
            if dv:
                try:
                    dv = todo.parse_data(dv)
                except Exception:
                    return jsonify({'error': 'data_vencimento inválida'}), 400
            fields.append('data_vencimento=?'); params.append(dv)
        if not fields:
            return jsonify({'error': 'nada para atualizar'}), 400
        params.append(task_id)
        cur.execute(f"UPDATE tarefas SET {', '.join(fields)} WHERE id=?", params)
        con.commit()
        if cur.rowcount == 0:
            return jsonify({'error': 'not found'}), 404
    finally:
        con.close()
    return jsonify({'status': 'updated'})

@app.post('/api/tasks/<int:task_id>/done')
def api_tasks_done(task_id: int):
    if not api_token_valid(request):
        return jsonify({'error': 'invalid token'}), 401
    ok = todo.concluir_tarefa(task_id)
    if not ok:
        return jsonify({'error': 'not found'}), 404
    return jsonify({'status': 'ok'})

@app.delete('/api/tasks/<int:task_id>')
def api_tasks_delete(task_id: int):
    if not api_token_valid(request):
        return jsonify({'error': 'invalid token'}), 401
    ok = todo.excluir_tarefa(task_id)
    if not ok:
        return jsonify({'error': 'not found'}), 404
    return jsonify({'status': 'deleted'})

@app.get('/api/tasks/export.json')
def api_tasks_export_json():
    if not api_token_valid(request):
        return jsonify({'error': 'invalid token'}), 401
    rows = todo.listar_tarefas(None, None, None, False)
    data = []
    for (id_, titulo, desc, prio, concl, criacao, cat, venc, concl_data) in rows:
        data.append({
            'id': id_, 'titulo': titulo, 'descricao': desc, 'prioridade': prio,
            'concluida': bool(concl), 'data_criacao': criacao, 'categoria': cat,
            'data_vencimento': venc, 'data_conclusao': concl_data,
        })
    return jsonify(data)

@app.get('/api/tasks/export.csv')
def api_tasks_export_csv():
    if not api_token_valid(request):
        return jsonify({'error': 'invalid token'}), 401
    rows = todo.listar_tarefas(None, None, None, False)
    output = io.StringIO()
    writer = csv.writer(output)
    writer.writerow(['id','titulo','descricao','prioridade','concluida','data_criacao','categoria','data_vencimento','data_conclusao'])
    for r in rows:
        writer.writerow(r)
    resp = make_response(output.getvalue())
    resp.headers['Content-Type'] = 'text/csv; charset=utf-8'
    resp.headers['Content-Disposition'] = 'attachment; filename="tarefas.csv"'
    return resp

# -------------------- Admin & Profile --------------------

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    user = auth.get_user_by_id(session['user_id'])
    if request.method == 'POST':
        current_pwd = request.form.get('current_password')
        new_pwd = request.form.get('new_password')
        confirm_pwd = request.form.get('confirm_password')
        
        if not auth.authenticate_user(user['username'], current_pwd):
            flash('Senha atual incorreta.', 'err')
            return render_template('profile.html', user=user)
        
        if new_pwd != confirm_pwd:
            flash('As senhas não coincidem.', 'err')
            return render_template('profile.html', user=user)
        
        if len(new_pwd) < 4:
            flash('Senha deve ter ao menos 4 caracteres.', 'err')
            return render_template('profile.html', user=user)
        
        auth.update_password(session['user_id'], new_pwd)
        flash('Senha alterada com sucesso.', 'ok')
        return redirect(url_for('profile'))
    
    return render_template('profile.html', user=user)

@app.route('/admin/users')
@login_required
@permission_required('criar_usuario')
def admin_users():
    users = auth.list_users()
    grupos = auth.list_grupos()
    return render_template('admin_users.html', users=users, grupos=grupos)

@app.route('/admin/users/new', methods=['GET', 'POST'])
@login_required
@permission_required('criar_usuario')
def admin_users_new():
    grupos = auth.list_grupos()
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        grupo_id = request.form.get('grupo_id')
        
        if not username or not password or not grupo_id:
            flash('Todos os campos são obrigatórios.', 'err')
            return render_template('admin_users_new.html', grupos=grupos)
        
        try:
            auth.create_user(username, password, int(grupo_id))
            flash(f'Usuário {username} criado com sucesso.', 'ok')
            return redirect(url_for('admin_users'))
        except Exception as e:
            flash(f'Erro ao criar usuário: {str(e)}', 'err')
    
    return render_template('admin_users_new.html', grupos=grupos)

@app.post('/admin/users/<int:user_id>/delete')
@login_required
@permission_required('criar_usuario')
def admin_users_delete(user_id: int):
    if user_id == session['user_id']:
        flash('Você não pode excluir seu próprio usuário.', 'err')
        return redirect(url_for('admin_users'))
    
    if auth.delete_user(user_id):
        flash('Usuário excluído.', 'ok')
    else:
        flash('Usuário não encontrado.', 'err')
    return redirect(url_for('admin_users'))

@app.post('/admin/users/<int:user_id>/group')
@login_required
@permission_required('gerenciar_grupos')
def admin_users_update_group(user_id: int):
    if user_id == session['user_id']:
        flash('Você não pode alterar seu próprio grupo.', 'err')
        return redirect(url_for('admin_users'))
    try:
        grupo_id = int(request.form.get('grupo_id', '0'))
    except ValueError:
        flash('Grupo inválido.', 'err')
        return redirect(url_for('admin_users'))
    if auth.update_user_group(user_id, grupo_id):
        flash('Grupo do usuário atualizado.', 'ok')
    else:
        flash('Não foi possível atualizar o grupo (verifique o grupo).', 'err')
    return redirect(url_for('admin_users'))

@app.route('/admin/groups')
@login_required
@permission_required('gerenciar_grupos')
def admin_groups():
    grupos = auth.list_grupos()
    return render_template('admin_groups.html', grupos=grupos)

# -------------------- Dashboard --------------------

@app.route('/dashboard')
@login_required
def dashboard():
    stats = automacao.get_dashboard_stats()
    return render_template('dashboard.html', stats=stats)

# -------------------- Automação --------------------

@app.route('/automacao')
@login_required
def automacao_list():
    tarefas_auto = automacao.listar_tarefas_automaticas()
    return render_template('automacao.html', tarefas=tarefas_auto)

@app.route('/automacao/new', methods=['GET', 'POST'])
@login_required
@permission_required('criar_tarefa')
def automacao_new():
    if request.method == 'POST':
        titulo = request.form.get('titulo')
        descricao = request.form.get('descricao')
        prioridade = request.form.get('prioridade') or 'media'
        categoria = request.form.get('categoria')
        periodicidade = int(request.form.get('periodicidade_dias', 1))
        offset = int(request.form.get('vencimento_offset_dias', 0))
        
        if not titulo:
            flash('Título é obrigatório.', 'err')
            return render_template('automacao_new.html')
        
        automacao.criar_tarefa_automatica(titulo, descricao, prioridade, categoria, periodicidade, offset)
        flash(f'Automação "{titulo}" criada. Tarefas serão criadas a cada {periodicidade} dias.', 'ok')
        return redirect(url_for('automacao_list'))
    
    return render_template('automacao_new.html')

@app.post('/automacao/<int:auto_id>/toggle')
@login_required
def automacao_toggle(auto_id: int):
    if automacao.toggle_tarefa_automatica(auto_id):
        flash('Automação atualizada.', 'ok')
    else:
        flash('Automação não encontrada.', 'err')
    return redirect(url_for('automacao_list'))

@app.post('/automacao/<int:auto_id>/delete')
@login_required
@permission_required('excluir_tarefa')
def automacao_delete(auto_id: int):
    if automacao.excluir_tarefa_automatica(auto_id):
        flash('Automação excluída.', 'ok')
    else:
        flash('Automação não encontrada.', 'err')
    return redirect(url_for('automacao_list'))

@app.post('/automacao/executar')
@login_required
def automacao_executar():
    criadas = automacao.executar_tarefas_automaticas(session.get('user_id'))
    flash(f'{criadas} tarefa(s) criada(s) automaticamente.', 'ok')
    return redirect(url_for('automacao_list'))

if __name__ == '__main__':
    # Para uso mobile na mesma rede, host='0.0.0.0'
    app.run(host='0.0.0.0', port=5000, debug=True)
