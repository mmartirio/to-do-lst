import sqlite3
import os
import hashlib
import json
from typing import Optional, Dict, List

DB_NAME = "tarefas.db"

def get_db_path() -> str:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, DB_NAME)

def connect_db():
    return sqlite3.connect(get_db_path())

def hash_password(password: str) -> str:
    return hashlib.sha256(password.encode()).hexdigest()

def init_user_tables():
    con = connect_db()
    try:
        cur = con.cursor()
        # Tabela de grupos
        cur.execute("""
            CREATE TABLE IF NOT EXISTS grupos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                nome TEXT UNIQUE NOT NULL,
                permissoes TEXT NOT NULL
            )
        """)
        # Tabela de usuários
        cur.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                grupo_id INTEGER NOT NULL,
                FOREIGN KEY (grupo_id) REFERENCES grupos(id)
            )
        """)
        con.commit()
    finally:
        con.close()

def seed_initial_data():
    """Cria grupos padrão e usuário admin se não existirem"""
    con = connect_db()
    try:
        cur = con.cursor()
        
        # Grupos padrão
        grupos_padrao = [
            ('Admin', json.dumps({
                'criar_usuario': True,
                'alterar_senha': True,
                'criar_tarefa': True,
                'editar_tarefa': True,
                'excluir_tarefa': True,
                'gerenciar_grupos': True
            })),
            ('Editor', json.dumps({
                'criar_usuario': False,
                'alterar_senha': True,
                'criar_tarefa': True,
                'editar_tarefa': True,
                'excluir_tarefa': True,
                'gerenciar_grupos': False
            })),
            ('Visualizador', json.dumps({
                'criar_usuario': False,
                'alterar_senha': True,
                'criar_tarefa': False,
                'editar_tarefa': False,
                'excluir_tarefa': False,
                'gerenciar_grupos': False
            }))
        ]
        
        for nome, perms in grupos_padrao:
            cur.execute("SELECT id FROM grupos WHERE nome = ?", (nome,))
            if not cur.fetchone():
                cur.execute("INSERT INTO grupos (nome, permissoes) VALUES (?, ?)", (nome, perms))
        
        # Usuário admin padrão (senha: admin)
        cur.execute("SELECT id FROM users WHERE username = 'admin'")
        if not cur.fetchone():
            cur.execute("SELECT id FROM grupos WHERE nome = 'Admin'")
            admin_grupo = cur.fetchone()
            if admin_grupo:
                cur.execute("INSERT INTO users (username, password_hash, grupo_id) VALUES (?, ?, ?)",
                           ('admin', hash_password('admin'), admin_grupo[0]))
        
        con.commit()
    finally:
        con.close()

def authenticate_user(username: str, password: str) -> Optional[Dict]:
    """Retorna dados do usuário se credenciais válidas"""
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("""
            SELECT u.id, u.username, u.grupo_id, g.nome, g.permissoes
            FROM users u
            JOIN grupos g ON u.grupo_id = g.id
            WHERE u.username = ? AND u.password_hash = ?
        """, (username, hash_password(password)))
        row = cur.fetchone()
        if row:
            return {
                'id': row[0],
                'username': row[1],
                'grupo_id': row[2],
                'grupo_nome': row[3],
                'permissoes': json.loads(row[4])
            }
        return None
    finally:
        con.close()

def get_user_by_id(user_id: int) -> Optional[Dict]:
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("""
            SELECT u.id, u.username, u.grupo_id, g.nome, g.permissoes
            FROM users u
            JOIN grupos g ON u.grupo_id = g.id
            WHERE u.id = ?
        """, (user_id,))
        row = cur.fetchone()
        if row:
            return {
                'id': row[0],
                'username': row[1],
                'grupo_id': row[2],
                'grupo_nome': row[3],
                'permissoes': json.loads(row[4])
            }
        return None
    finally:
        con.close()

def create_user(username: str, password: str, grupo_id: int) -> int:
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("INSERT INTO users (username, password_hash, grupo_id) VALUES (?, ?, ?)",
                   (username, hash_password(password), grupo_id))
        con.commit()
        return cur.lastrowid
    finally:
        con.close()

def update_password(user_id: int, new_password: str) -> bool:
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("UPDATE users SET password_hash = ? WHERE id = ?",
                   (hash_password(new_password), user_id))
        con.commit()
        return cur.rowcount > 0
    finally:
        con.close()

def list_users() -> List[Dict]:
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("""
            SELECT u.id, u.username, g.nome, g.id
            FROM users u
            JOIN grupos g ON u.grupo_id = g.id
            ORDER BY u.username
        """)
        return [{'id': r[0], 'username': r[1], 'grupo': r[2], 'grupo_id': r[3]} for r in cur.fetchall()]
    finally:
        con.close()

def list_grupos() -> List[Dict]:
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("SELECT id, nome, permissoes FROM grupos ORDER BY nome")
        return [{'id': r[0], 'nome': r[1], 'permissoes': json.loads(r[2])} for r in cur.fetchall()]
    finally:
        con.close()

def delete_user(user_id: int) -> bool:
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("DELETE FROM users WHERE id = ?", (user_id,))
        con.commit()
        return cur.rowcount > 0
    finally:
        con.close()

def update_user_group(user_id: int, grupo_id: int) -> bool:
    """Atualiza o grupo do usuário. Retorna True se atualizou."""
    con = connect_db()
    try:
        cur = con.cursor()
        # valida grupo existente
        cur.execute("SELECT id FROM grupos WHERE id = ?", (grupo_id,))
        if not cur.fetchone():
            return False
        cur.execute("UPDATE users SET grupo_id = ? WHERE id = ?", (grupo_id, user_id))
        con.commit()
        return cur.rowcount > 0
    finally:
        con.close()
