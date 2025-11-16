import sqlite3
import os
from typing import List, Dict, Tuple
from datetime import datetime, timedelta

DB_NAME = "tarefas.db"

def get_db_path() -> str:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, DB_NAME)

def connect_db():
    return sqlite3.connect(get_db_path())

def init_automacao_tables():
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("""
            CREATE TABLE IF NOT EXISTS tarefas_automaticas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                descricao TEXT,
                prioridade TEXT DEFAULT 'media',
                categoria TEXT,
                periodicidade_dias INTEGER NOT NULL,
                vencimento_offset_dias INTEGER DEFAULT 0,
                ativa INTEGER DEFAULT 1,
                ultima_criacao TEXT
            )
        """)
        con.commit()
    finally:
        con.close()

def criar_tarefa_automatica(titulo: str, descricao: str, prioridade: str, categoria: str, periodicidade_dias: int, vencimento_offset_dias: int) -> int:
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("""
            INSERT INTO tarefas_automaticas (titulo, descricao, prioridade, categoria, periodicidade_dias, vencimento_offset_dias)
            VALUES (?, ?, ?, ?, ?, ?)
        """, (titulo, descricao, prioridade, categoria, periodicidade_dias, vencimento_offset_dias))
        con.commit()
        return cur.lastrowid
    finally:
        con.close()

def listar_tarefas_automaticas() -> List[Dict]:
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("""
            SELECT id, titulo, descricao, prioridade, categoria, periodicidade_dias, vencimento_offset_dias, ativa, ultima_criacao
            FROM tarefas_automaticas
            ORDER BY ativa DESC, titulo
        """)
        rows = cur.fetchall()
        return [{
            'id': r[0], 'titulo': r[1], 'descricao': r[2], 'prioridade': r[3],
            'categoria': r[4], 'periodicidade_dias': r[5], 'vencimento_offset_dias': r[6],
            'ativa': bool(r[7]), 'ultima_criacao': r[8]
        } for r in rows]
    finally:
        con.close()

def toggle_tarefa_automatica(auto_id: int) -> bool:
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("UPDATE tarefas_automaticas SET ativa = NOT ativa WHERE id = ?", (auto_id,))
        con.commit()
        return cur.rowcount > 0
    finally:
        con.close()

def excluir_tarefa_automatica(auto_id: int) -> bool:
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("DELETE FROM tarefas_automaticas WHERE id = ?", (auto_id,))
        con.commit()
        return cur.rowcount > 0
    finally:
        con.close()

def executar_tarefas_automaticas(criada_por: int | None = None):
    """Cria tarefas baseadas nas automações ativas"""
    import todo
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("""
            SELECT id, titulo, descricao, prioridade, categoria, periodicidade_dias, vencimento_offset_dias, ultima_criacao
            FROM tarefas_automaticas
            WHERE ativa = 1
        """)
        
        hoje = datetime.now().date()
        criadas = 0
        
        for row in cur.fetchall():
            auto_id, titulo, desc, prio, cat, periodo, offset, ultima = row
            deve_criar = False
            
            if ultima is None:
                deve_criar = True
            else:
                ultima_data = datetime.fromisoformat(ultima).date()
                if (hoje - ultima_data).days >= periodo:
                    deve_criar = True
            
            if deve_criar:
                vencimento = (hoje + timedelta(days=offset)).isoformat() if offset > 0 else None
                todo.add_tarefa(titulo, desc, prio, cat, vencimento, criada_por)
                
                # Atualizar última criação
                cur.execute("UPDATE tarefas_automaticas SET ultima_criacao = ? WHERE id = ?", 
                           (datetime.now().isoformat(), auto_id))
                criadas += 1
        
        con.commit()
        return criadas
    finally:
        con.close()

def get_dashboard_stats() -> Dict:
    """Retorna estatísticas para o dashboard"""
    con = connect_db()
    try:
        cur = con.cursor()
        
        # Total pendentes e concluídas
        cur.execute("SELECT COUNT(*) FROM tarefas WHERE concluida = 0")
        pendentes = cur.fetchone()[0]
        
        cur.execute("SELECT COUNT(*) FROM tarefas WHERE concluida = 1")
        concluidas = cur.fetchone()[0]
        
        # Tarefas por categoria (top 10)
        cur.execute("""
            SELECT categoria, COUNT(*) as total
            FROM tarefas
            WHERE categoria IS NOT NULL AND categoria != ''
            GROUP BY categoria
            ORDER BY total DESC
            LIMIT 10
        """)
        categorias = [{'nome': r[0], 'total': r[1]} for r in cur.fetchall()]
        
        # Tarefas por prioridade
        cur.execute("""
            SELECT prioridade, COUNT(*) as total
            FROM tarefas
            GROUP BY prioridade
        """)
        prioridades = {r[0]: r[1] for r in cur.fetchall()}
        
        # Top usuário por tarefas concluídas (atribuição em tarefas.concluida_por)
        cur.execute(
            """
            SELECT u.username, COUNT(*) AS total
            FROM tarefas t
            JOIN users u ON u.id = t.concluida_por
            WHERE t.concluida = 1 AND t.concluida_por IS NOT NULL
            GROUP BY t.concluida_por
            ORDER BY total DESC
            LIMIT 1
            """
        )
        row = cur.fetchone()
        if row:
            top_usuario = {'nome': row[0], 'total': row[1]}
        else:
            top_usuario = {'nome': '—', 'total': 0}

        # Top criador por tarefas criadas (atribuição em tarefas.criada_por)
        cur.execute(
            """
            SELECT u.username, COUNT(*) AS total
            FROM tarefas t
            JOIN users u ON u.id = t.criada_por
            WHERE t.criada_por IS NOT NULL
            GROUP BY t.criada_por
            ORDER BY total DESC
            LIMIT 5
            """
        )
        rows = cur.fetchall()
        if rows:
            top_criador = {'nome': rows[0][0], 'total': rows[0][1]}
            criadores = [{'nome': r[0], 'total': r[1]} for r in rows]
        else:
            top_criador = {'nome': '—', 'total': 0}
            criadores = []
        
        return {
            'pendentes': pendentes,
            'concluidas': concluidas,
            'total': pendentes + concluidas,
            'categorias': categorias,
            'prioridades': prioridades,
                'top_usuario': top_usuario,
                'top_criador': top_criador,
                'criadores': criadores
        }
    finally:
        con.close()
