import pytest
from pydantic import ValidationError

from backend.estados import Estado, TransicaoInvalida, validar_transicao
from backend.schemas import DecisaoAnalista, DicionarioResposta, SolicitacaoCriar


def test_fluxo_principal_valido():
    caminho = [Estado.RECEBIDA, Estado.EM_PROCESSAMENTO, Estado.AGUARDANDO_REVISAO,
               Estado.APROVADA, Estado.RESPONDIDA]
    for atual, novo in zip(caminho, caminho[1:]):
        validar_transicao(atual, novo)


def test_nao_responde_sem_aprovacao():
    with pytest.raises(TransicaoInvalida):
        validar_transicao(Estado.AGUARDANDO_REVISAO, Estado.RESPONDIDA)


def test_complementacao_volta_ao_processamento():
    validar_transicao(Estado.AGUARDANDO_COMPLEMENTACAO, Estado.EM_PROCESSAMENTO)


def test_justificativa_obrigatoria_ao_reprovar():
    with pytest.raises(ValidationError):
        DecisaoAnalista(decisao="reprovar")
    DecisaoAnalista(decisao="aprovar")  # aprovar dispensa justificativa


def test_categoria_invalida():
    with pytest.raises(ValidationError):
        SolicitacaoCriar(categoria="SEP99", descricao="teste de categoria")


def test_versao_publica_esconde_campos_internos():
    d = DicionarioResposta(protocolo="SEP-2026-0001", categoria="SEP01",
                           dados_extraidos={"cpf": "000"}, minuta_resposta="Texto")
    publica = d.versao_publica()
    assert "dados_extraidos" not in publica
    assert publica["resposta"] == "Texto"


def test_senha_guardada_com_hash():
    from backend.seguranca import cpf_valido, gerar_hash_senha, verificar_senha
    h = gerar_hash_senha("Seplag2026")
    assert "Seplag2026" not in h
    assert verificar_senha("Seplag2026", h) and not verificar_senha("seplag2026", h)
    assert cpf_valido("529.982.247-25") and not cpf_valido("111.111.111-11")
