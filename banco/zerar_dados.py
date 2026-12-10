"""Apaga os dados de SIMULAÇÃO (gerados por banco/gerar_dados.py) e mantém os testes reais.

Uso (na pasta seplag-inteligente):
    py -m banco.zerar_dados          # apaga só a simulação (os 500 pedidos e usuario001@exemplo.com ...)
    py -m banco.zerar_dados --tudo   # apaga TODAS as solicitações (mantém as contas)

Ficam sempre: as contas de demonstração (Ana, Pedro, Carlos, Beatriz) e as contas criadas
pela tela "Criar conta". Os arquivos anexados ficam em armazenamento/ (não são apagados).
"""
import argparse

from sqlalchemy import delete, select

from backend.db import SessionLocal
from backend.modelos import Documento, HistoricoEstado, LogAuditoria, Sessao, Solicitacao, Usuario

PADRAO_SIMULACAO = "usuario%@exemplo.com"  # e-mails criados pelo gerar_dados
# Os usuários simulados só são apagados depois que os pedidos deles foram removidos.


def zerar(tudo: bool = False) -> dict:
    with SessionLocal() as s:
        simulados = s.scalars(select(Usuario.id).where(Usuario.email.like(PADRAO_SIMULACAO))).all()
        consulta = select(Solicitacao.id, Solicitacao.protocolo)
        if not tudo:
            # Pedido feito pelo site sempre grava o log "solicitacao_recebida";
            # os da simulação nunca gravam (inclusive os que caíram para Ana e Pedro).
            reais = select(LogAuditoria.protocolo).where(LogAuditoria.etapa == "solicitacao_recebida")
            consulta = consulta.where(Solicitacao.protocolo.not_in(reais))
        linhas = s.execute(consulta).all()
        ids = [i for i, _ in linhas]
        protocolos = [p for _, p in linhas]

        for lote in range(0, len(ids), 500):  # em lotes, para o SQLite aceitar
            parte_ids, parte_prot = ids[lote:lote + 500], protocolos[lote:lote + 500]
            s.execute(delete(Documento).where(Documento.solicitacao_id.in_(parte_ids)))
            s.execute(delete(HistoricoEstado).where(HistoricoEstado.solicitacao_id.in_(parte_ids)))
            s.execute(delete(LogAuditoria).where(LogAuditoria.protocolo.in_(parte_prot)))
            s.execute(delete(Solicitacao).where(Solicitacao.id.in_(parte_ids)))
        com_pedido = set(s.scalars(select(Solicitacao.solicitante_id)).all())
        simulados = [u for u in simulados if u not in com_pedido]
        s.execute(delete(Sessao).where(Sessao.usuario_id.in_(simulados)))
        s.execute(delete(Usuario).where(Usuario.id.in_(simulados)))
        s.commit()
        restantes = s.query(Solicitacao).count()
    return {"solicitacoes_apagadas": len(ids), "usuarios_apagados": len(simulados),
            "solicitacoes_restantes": restantes}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--tudo", action="store_true", help="apaga todas as solicitações, inclusive os testes")
    a = p.parse_args()
    if a.tudo and input("Apagar TODAS as solicitações? Digite SIM: ").strip().upper() != "SIM":
        raise SystemExit("Cancelado.")
    r = zerar(a.tudo)
    print(f"Apagadas {r['solicitacoes_apagadas']} solicitações e {r['usuarios_apagados']} usuários "
          f"simulados. Restam {r['solicitacoes_restantes']} solicitações.")
