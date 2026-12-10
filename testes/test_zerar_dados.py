from sqlalchemy import select


def test_zerar_mantem_testes_reais():
    from backend.criar_banco import criar
    from backend.db import Base, SessionLocal, engine
    from backend.modelos import Solicitacao, Usuario
    from backend.servicos import gerar_protocolo
    from banco.gerar_dados import gerar
    from banco.zerar_dados import zerar

    Base.metadata.drop_all(engine)
    criar()
    gerar(qtd_usuarios=20, qtd_solicitacoes=30)
    with SessionLocal() as s:
        ana = s.scalar(select(Usuario).where(Usuario.email == "ana@exemplo.com"))
        from backend.auditoria import registrar
        protocolo = gerar_protocolo(s)
        s.add(Solicitacao(protocolo=protocolo, solicitante_id=ana.id,
                          categoria="SEP07", descricao="teste real"))
        registrar(s, "solicitacao_recebida", protocolo)  # o que o site grava ao criar
        s.commit()

    gerar(qtd_usuarios=20, qtd_solicitacoes=30)  # rodar de novo não pode repetir protocolo
    r = zerar()
    assert r["solicitacoes_restantes"] == 1 and r["usuarios_apagados"] > 0
    with SessionLocal() as s:
        assert s.scalar(select(Usuario).where(Usuario.email == "ana@exemplo.com"))
        assert not s.scalars(select(Usuario).where(Usuario.email.like("usuario%@exemplo.com"))).all()
        novo = gerar_protocolo(s)
        assert novo not in s.scalars(select(Solicitacao.protocolo)).all()
    Base.metadata.drop_all(engine)
