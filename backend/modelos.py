"""Tabelas operacionais e de auditoria (RF04, RF12)."""
from datetime import datetime

from sqlalchemy import JSON, DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from backend.db import Base, schema
from backend.estados import Estado

OP = schema("operacional")
AUD = schema("auditoria")


def _fk(tabela: str) -> str:
    return f"{OP}.{tabela}.id" if OP else f"{tabela}.id"


class Usuario(Base):
    __tablename__ = "usuarios"
    __table_args__ = {"schema": OP}

    id: Mapped[int] = mapped_column(primary_key=True)
    nome: Mapped[str] = mapped_column(String(120))
    email: Mapped[str] = mapped_column(String(120), unique=True)
    cpf: Mapped[str | None] = mapped_column(String(11), unique=True)
    perfil: Mapped[str] = mapped_column(String(20))  # CIDADAO | ANALISTA | GESTOR
    senha_hash: Mapped[str | None] = mapped_column(String(200))  # None = não pode entrar
    ativo: Mapped[bool] = mapped_column(default=True)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class Sessao(Base):
    """Sessões de login. Guardamos só o hash do token."""
    __tablename__ = "sessoes"
    __table_args__ = {"schema": OP}

    id: Mapped[int] = mapped_column(primary_key=True)
    usuario_id: Mapped[int] = mapped_column(ForeignKey(_fk("usuarios")), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    criada_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    expira_em: Mapped[datetime] = mapped_column(DateTime)
    encerrada: Mapped[bool] = mapped_column(default=False)


class Solicitacao(Base):
    __tablename__ = "solicitacoes"
    __table_args__ = {"schema": OP}

    id: Mapped[int] = mapped_column(primary_key=True)
    protocolo: Mapped[str] = mapped_column(String(20), unique=True, index=True)
    solicitante_id: Mapped[int] = mapped_column(ForeignKey(_fk("usuarios")))
    categoria: Mapped[str] = mapped_column(String(10), index=True)
    concurso: Mapped[str | None] = mapped_column(String(50))
    descricao: Mapped[str] = mapped_column(Text)
    situacao: Mapped[str] = mapped_column(String(40), default=Estado.RECEBIDA.value, index=True)
    dicionario: Mapped[dict | None] = mapped_column(JSON)       # DicionarioResposta (interno)
    resposta_publica: Mapped[str | None] = mapped_column(Text)  # só após aprovação
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)

    documentos: Mapped[list["Documento"]] = relationship(back_populates="solicitacao")
    historico: Mapped[list["HistoricoEstado"]] = relationship(back_populates="solicitacao",
                                                             order_by="HistoricoEstado.id")


class Documento(Base):
    __tablename__ = "documentos"
    __table_args__ = {"schema": OP}

    id: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(ForeignKey(_fk("solicitacoes")))
    nome_original: Mapped[str] = mapped_column(String(255))
    caminho: Mapped[str] = mapped_column(String(500))
    formato: Mapped[str] = mapped_column(String(10))
    tamanho_bytes: Mapped[int] = mapped_column(Integer)
    hash_sha256: Mapped[str] = mapped_column(String(64))
    texto_extraido: Mapped[str | None] = mapped_column(Text)
    dados_extraidos: Mapped[dict | None] = mapped_column(JSON)
    erro_leitura: Mapped[str | None] = mapped_column(Text)
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    solicitacao: Mapped[Solicitacao] = relationship(back_populates="documentos")


class HistoricoEstado(Base):
    """Toda mudança de estado e toda decisão humana fica registrada (nunca sobrescrita)."""
    __tablename__ = "historico_estados"
    __table_args__ = {"schema": OP}

    id: Mapped[int] = mapped_column(primary_key=True)
    solicitacao_id: Mapped[int] = mapped_column(ForeignKey(_fk("solicitacoes")))
    estado_anterior: Mapped[str | None] = mapped_column(String(40))
    estado_novo: Mapped[str] = mapped_column(String(40))
    responsavel_id: Mapped[int | None] = mapped_column(Integer)
    decisao: Mapped[str | None] = mapped_column(String(40))
    justificativa: Mapped[str | None] = mapped_column(Text)
    versao_dicionario: Mapped[int | None] = mapped_column(Integer)
    data: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    solicitacao: Mapped[Solicitacao] = relationship(back_populates="historico")


class LogAuditoria(Base):
    __tablename__ = "logs"
    __table_args__ = {"schema": AUD}

    id: Mapped[int] = mapped_column(primary_key=True)
    protocolo: Mapped[str | None] = mapped_column(String(20), index=True)
    etapa: Mapped[str] = mapped_column(String(60))
    ferramenta: Mapped[str | None] = mapped_column(String(60))
    modelo: Mapped[str | None] = mapped_column(String(60))
    versao_prompt: Mapped[str | None] = mapped_column(String(20))
    fontes: Mapped[list | None] = mapped_column(JSON)
    duracao_ms: Mapped[int | None] = mapped_column(Integer)
    sucesso: Mapped[bool] = mapped_column(default=True)
    erro: Mapped[str | None] = mapped_column(Text)
    data: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)


class RelatorioGerencial(Base):
    """RF08 — minuta do relatório gerencial. Guarda a foto dos indicadores usados (não recalcula)."""
    __tablename__ = "relatorios_gerenciais"
    __table_args__ = {"schema": OP}

    id: Mapped[int] = mapped_column(primary_key=True)
    codigo: Mapped[str] = mapped_column(String(20), unique=True, index=True)  # REL-AAAA-NNNN
    filtros: Mapped[dict] = mapped_column(JSON)                  # período, serviços, situações
    indicadores: Mapped[dict] = mapped_column(JSON)              # kpis + tabelas usados no texto
    versao_dados: Mapped[str] = mapped_column(String(40))        # hash dos indicadores + data
    texto: Mapped[str] = mapped_column(Text)                     # versão atual (editável)
    verificacoes: Mapped[list | None] = mapped_column(JSON)      # ex.: números não encontrados
    versao: Mapped[int] = mapped_column(Integer, default=1)
    situacao: Mapped[str] = mapped_column(String(30), default="aguardando_revisao", index=True)
    modelo: Mapped[str | None] = mapped_column(String(80))
    versao_prompt: Mapped[str | None] = mapped_column(String(20))
    criado_por: Mapped[int] = mapped_column(ForeignKey(_fk("usuarios")))
    criado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)
    atualizado_em: Mapped[datetime] = mapped_column(DateTime, default=datetime.now, onupdate=datetime.now)

    historico: Mapped[list["HistoricoRelatorio"]] = relationship(back_populates="relatorio",
                                                                 order_by="HistoricoRelatorio.id")


class HistoricoRelatorio(Base):
    """RF09 — geração, revisões e decisões do gestor (nunca sobrescrito)."""
    __tablename__ = "historico_relatorios"
    __table_args__ = {"schema": OP}

    id: Mapped[int] = mapped_column(primary_key=True)
    relatorio_id: Mapped[int] = mapped_column(ForeignKey(_fk("relatorios_gerenciais")))
    evento: Mapped[str] = mapped_column(String(30))   # gerado | reprocessado | aprovar | reprovar | solicitar_correcao
    situacao_anterior: Mapped[str | None] = mapped_column(String(30))
    situacao_nova: Mapped[str] = mapped_column(String(30))
    responsavel_id: Mapped[int | None] = mapped_column(Integer)
    justificativa: Mapped[str | None] = mapped_column(Text)
    versao: Mapped[int] = mapped_column(Integer)
    texto: Mapped[str | None] = mapped_column(Text)   # texto da versão revisada
    data: Mapped[datetime] = mapped_column(DateTime, default=datetime.now)

    relatorio: Mapped[RelatorioGerencial] = relationship(back_populates="historico")
