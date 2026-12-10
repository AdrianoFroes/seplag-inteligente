"""Esquemas Pydantic: entradas da API e dicionário de resposta (RF10)."""
from datetime import datetime
from typing import Literal, Optional

from pydantic import BaseModel, Field, model_validator

from backend.config import SERVICOS
from backend.estados import DECISOES_COM_JUSTIFICATIVA, Estado

VERSAO_ESQUEMA_DICIONARIO = "1.0"


# ---------- Solicitações (RF01) ----------
class SolicitacaoCriar(BaseModel):
    categoria: str = Field(description="Código do serviço, ex.: SEP01")
    descricao: str = Field(min_length=5, max_length=5000)
    concurso: Optional[str] = None

    @model_validator(mode="after")
    def categoria_valida(self):
        if self.categoria not in SERVICOS:
            raise ValueError(f"Categoria inválida. Use uma de: {', '.join(SERVICOS)}")
        return self


class Complementacao(BaseModel):
    texto: str = Field(min_length=2, max_length=5000)


class SolicitacaoSaida(BaseModel):
    id: int
    protocolo: str
    categoria: str
    descricao: str
    situacao: Estado
    criado_em: datetime
    resposta_publica: Optional[str] = None

    model_config = {"from_attributes": True}


# ---------- Dicionário de resposta (RF10, contrato p. 8) ----------
class Fonte(BaseModel):
    documento_id: str
    titulo: str
    url: Optional[str] = None
    pagina: Optional[int] = None
    trecho: Optional[str] = None


class Verificacao(BaseModel):
    descricao: str
    resultado: Literal["ok", "falha", "nao_verificado"]


class Revisao(BaseModel):
    decisao: Literal["aprovar", "reprovar", "solicitar_correcao", "solicitar_complementacao"]
    responsavel_id: int
    data: datetime
    versao_aprovada: Optional[int] = None
    justificativa: Optional[str] = None


class DicionarioResposta(BaseModel):
    versao_esquema: str = VERSAO_ESQUEMA_DICIONARIO
    protocolo: str
    categoria: str
    dados_extraidos: dict = Field(default_factory=dict)
    verificacoes: list[Verificacao] = Field(default_factory=list)
    fontes: list[Fonte] = Field(default_factory=list)
    pendencias: list[str] = Field(default_factory=list)
    resultado_proposto: Optional[str] = None
    minuta_resposta: Optional[str] = None
    versao: int = 1
    situacao: Estado = Estado.AGUARDANDO_REVISAO
    revisao: Optional[Revisao] = None

    def versao_publica(self) -> dict:
        """Somente os campos autorizados para o cidadão (contrato p. 8)."""
        return {
            "protocolo": self.protocolo,
            "categoria": self.categoria,
            "resposta": self.minuta_resposta,
            "pendencias": self.pendencias,
            "fontes": [f.titulo for f in self.fontes],
        }


# ---------- Decisão do analista ----------
class DecisaoAnalista(BaseModel):
    decisao: Literal["aprovar", "reprovar", "solicitar_correcao", "solicitar_complementacao"]
    justificativa: Optional[str] = None
    minuta_editada: Optional[str] = None

    @model_validator(mode="after")
    def exige_justificativa(self):
        if self.decisao in DECISOES_COM_JUSTIFICATIVA and not (self.justificativa or "").strip():
            raise ValueError("Justificativa obrigatória para esta decisão.")
        return self
