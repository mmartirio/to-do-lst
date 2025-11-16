#!/usr/bin/env python3
import argparse
import os
import sqlite3
from datetime import datetime, date
from typing import Optional, List, Tuple

DB_NAME = "tarefas.db"


def get_db_path() -> str:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    return os.path.join(base_dir, DB_NAME)


def connect_db():
    return sqlite3.connect(get_db_path())


def init_db() -> None:
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute(
            """
            CREATE TABLE IF NOT EXISTS tarefas (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                titulo TEXT NOT NULL,
                descricao TEXT,
                prioridade TEXT CHECK (prioridade IN ('baixa','media','alta')) NOT NULL DEFAULT 'media',
                concluida INTEGER NOT NULL DEFAULT 0,
                data_criacao TEXT NOT NULL DEFAULT (datetime('now')),
                categoria TEXT,
                data_vencimento TEXT,
                data_conclusao TEXT
            )
            """
        )
        con.commit()
    finally:
        con.close()


def ensure_columns() -> None:
    # Pequena migração para garantir colunas bônus, caso a tabela exista antiga
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("PRAGMA table_info(tarefas)")
        cols = {row[1] for row in cur.fetchall()}
        wanted = [
            ("categoria", "TEXT"),
            ("data_vencimento", "TEXT"),
            ("data_conclusao", "TEXT"),
            ("concluida_por", "INTEGER"),
            ("criada_por", "INTEGER"),
        ]
        for name, coltype in wanted:
            if name not in cols:
                cur.execute(f"ALTER TABLE tarefas ADD COLUMN {name} {coltype}")
        con.commit()
    finally:
        con.close()


PRIORIDADES_MAP = {
    "1": "baixa",
    "baixa": "baixa",
    "2": "media",
    "media": "media",
    "média": "media",
    "3": "alta",
    "alta": "alta",
}


STATUS_MAP = {
    "pendente": 0,
    "pendentes": 0,
    "aberta": 0,
    "abertas": 0,
    "concluida": 1,
    "concluídas": 1,
    "concluidas": 1,
    "fechada": 1,
    "fechadas": 1,
}


def parse_prioridade(value: Optional[str]) -> Optional[str]:
    if value is None or value == '':
        return None
    v = value.strip().lower()
    if v in PRIORIDADES_MAP:
        return PRIORIDADES_MAP[v]
    raise argparse.ArgumentTypeError("prioridade deve ser 1/2/3 ou baixa/media/alta")


def parse_data(value: Optional[str]) -> Optional[str]:
    if value is None:
        return None
    v = value.strip()
    # Aceita formatos AAAA-MM-DD ou DD/MM/AAAA
    for fmt in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            d = datetime.strptime(v, fmt).date()
            return d.isoformat()
        except ValueError:
            pass
    raise argparse.ArgumentTypeError("data inválida. Use AAAA-MM-DD ou DD/MM/AAAA")


def add_tarefa(titulo: str, descricao: Optional[str], prioridade: Optional[str], categoria: Optional[str], data_vencimento: Optional[str], criada_por: Optional[int] = None) -> int:
    init_db()
    ensure_columns()
    prio = parse_prioridade(prioridade) or "media"
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute(
            """
            INSERT INTO tarefas (titulo, descricao, prioridade, categoria, data_vencimento, criada_por)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (titulo, descricao, prio, categoria, data_vencimento, criada_por),
        )
        con.commit()
        return cur.lastrowid
    finally:
        con.close()


def listar_tarefas(prioridade: Optional[str], status: Optional[str], categoria: Optional[str], atrasadas: bool, limit: Optional[int] = None, offset: Optional[int] = None) -> List[Tuple]:
    init_db()
    ensure_columns()
    filters = []
    params: List = []

    if prioridade:
        prio = parse_prioridade(prioridade)
        filters.append("prioridade = ?")
        params.append(prio)

    if status:
        st = status.strip().lower()
        if st not in STATUS_MAP:
            raise ValueError("status deve ser pendente ou concluida")
        filters.append("concluida = ?")
        params.append(STATUS_MAP[st])

    if categoria:
        filters.append("categoria = ?")
        params.append(categoria.strip())

    if atrasadas:
        # somente tarefas não concluídas e com vencimento anterior a hoje
        filters.append("concluida = 0 AND data_vencimento IS NOT NULL AND date(data_vencimento) < date('now')")

    where = (" WHERE " + " AND ".join(filters)) if filters else ""
    sql = f"""
        SELECT id, titulo, descricao, prioridade, concluida, data_criacao, categoria, data_vencimento, data_conclusao
        FROM tarefas
        {where}
        ORDER BY concluida ASC, prioridade DESC, date(data_vencimento) IS NULL, date(data_vencimento) ASC, id ASC
    """
    if limit is not None:
        sql += " LIMIT ?"
        params.append(limit)
        if offset is not None:
            sql += " OFFSET ?"
            params.append(offset)

    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        con.close()


def concluir_tarefa(tarefa_id: int, user_id: Optional[int] = None) -> bool:
    init_db()
    ensure_columns()
    con = connect_db()
    try:
        cur = con.cursor()
        if user_id is not None:
            cur.execute(
                "UPDATE tarefas SET concluida = 1, data_conclusao = datetime('now'), concluida_por = ? WHERE id = ?",
                (user_id, tarefa_id),
            )
        else:
            cur.execute(
                "UPDATE tarefas SET concluida = 1, data_conclusao = datetime('now') WHERE id = ?",
                (tarefa_id,),
            )
        con.commit()
        return cur.rowcount > 0
    finally:
        con.close()


def excluir_tarefa(tarefa_id: int) -> bool:
    init_db()
    ensure_columns()
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute("DELETE FROM tarefas WHERE id = ?", (tarefa_id,))
        con.commit()
        return cur.rowcount > 0
    finally:
        con.close()


def relatorio_concluidas(inicio: Optional[str], fim: Optional[str]) -> List[Tuple]:
    init_db()
    ensure_columns()
    filters = ["concluida = 1"]
    params: List = []

    if inicio:
        di = parse_data(inicio)
        filters.append("date(data_conclusao) >= date(?)")
        params.append(di)
    if fim:
        df = parse_data(fim)
        filters.append("date(data_conclusao) <= date(?)")
        params.append(df)

    where = " WHERE " + " AND ".join(filters)
    sql = f"""
        SELECT id, titulo, prioridade, categoria, date(data_conclusao)
        FROM tarefas
        {where}
        ORDER BY date(data_conclusao) ASC
    """
    con = connect_db()
    try:
        cur = con.cursor()
        cur.execute(sql, params)
        return cur.fetchall()
    finally:
        con.close()


def icon_status(concluida: int, data_vencimento: Optional[str]) -> str:
    if concluida:
        return "✔"
    if data_vencimento:
        try:
            dv = date.fromisoformat(data_vencimento)
            if dv < date.today():
                return "⚠"  # atrasada
        except Exception:
            pass
    return "·"


def print_lista(rows: List[Tuple]) -> None:
    if not rows:
        print("Nenhuma tarefa encontrada.")
        return
    headers = ["ID", "S", "Título", "Prioridade", "Categoria", "Vence", "Criada"]
    print(f"{headers[0]:>3} {headers[1]:1} {headers[2]:<30} {headers[3]:<9} {headers[4]:<12} {headers[5]:<10} {headers[6]:<19}")
    print("-" * 90)
    for (id_, titulo, desc, prio, concl, criacao, cat, venc, concl_data) in rows:
        s = icon_status(concl, venc)
        vence_disp = venc or ""
        cat_disp = cat or ""
        print(f"{id_:>3} {s:1} {titulo[:30]:<30} {prio:<9} {cat_disp[:12]:<12} {vence_disp:<10} {criacao:<19}")


def main(argv: Optional[List[str]] = None) -> None:
    parser = argparse.ArgumentParser(
        description="Gerenciador de Tarefas (To-Do) – SQLite/Terminal",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    # add
    p_add = sub.add_parser("add", help="Adicionar nova tarefa")
    p_add.add_argument("titulo", help="Título da tarefa")
    p_add.add_argument("-d", "--descricao", help="Descrição da tarefa")
    p_add.add_argument("-p", "--prioridade", help="Prioridade (1/2/3 ou baixa/media/alta)")
    p_add.add_argument("-c", "--categoria", help="Categoria opcional")
    p_add.add_argument("-v", "--vencimento", type=parse_data, help="Data de vencimento (AAAA-MM-DD ou DD/MM/AAAA)")

    # list
    p_list = sub.add_parser("list", help="Listar tarefas com filtros")
    p_list.add_argument("-p", "--prioridade", help="Filtrar por prioridade")
    p_list.add_argument("-s", "--status", help="Filtrar por status (pendente|concluida)")
    p_list.add_argument("-c", "--categoria", help="Filtrar por categoria")
    p_list.add_argument("-a", "--atrasadas", action="store_true", help="Somente atrasadas")

    # done
    p_done = sub.add_parser("done", help="Marcar tarefa(s) como concluída(s)")
    p_done.add_argument("ids", nargs="+", type=int, help="ID(s) da tarefa")

    # delete
    p_del = sub.add_parser("delete", help="Excluir tarefa(s)")
    p_del.add_argument("ids", nargs="+", type=int, help="ID(s) da tarefa")

    # report
    p_rep = sub.add_parser("report", help="Relatório de tarefas concluídas por período")
    p_rep.add_argument("-i", "--inicio", help="Data inicial (AAAA-MM-DD ou DD/MM/AAAA)")
    p_rep.add_argument("-f", "--fim", help="Data final (AAAA-MM-DD ou DD/MM/AAAA)")

    args = parser.parse_args(argv)

    if args.cmd == "add":
        new_id = add_tarefa(args.titulo, args.descricao, args.prioridade, args.categoria, args.vencimento)
        print(f"Tarefa adicionada com ID {new_id}.")
        return

    if args.cmd == "list":
        rows = listar_tarefas(args.prioridade, args.status, args.categoria, args.atrasadas)
        print_lista(rows)
        return

    if args.cmd == "done":
        ok_all = True
        for tid in args.ids:
            ok = concluir_tarefa(tid)
            if ok:
                print(f"Tarefa {tid} concluída.")
            else:
                print(f"Tarefa {tid} não encontrada.")
            ok_all = ok_all and ok
        return

    if args.cmd == "delete":
        for tid in args.ids:
            ok = excluir_tarefa(tid)
            if ok:
                print(f"Tarefa {tid} excluída.")
            else:
                print(f"Tarefa {tid} não encontrada.")
        return

    if args.cmd == "report":
        rows = relatorio_concluidas(args.inicio, args.fim)
        if not rows:
            print("Nenhuma tarefa concluída no período.")
            return
        print(f"{'ID':>3} {'Título':<30} {'Prio':<5} {'Categoria':<12} {'Conclusão':<10}")
        print("-" * 70)
        for id_, titulo, prio, cat, concl_data in rows:
            print(f"{id_:>3} {titulo[:30]:<30} {prio[:5]:<5} {(cat or '')[:12]:<12} {concl_data or '':<10}")
        return


if __name__ == "__main__":
    main()
