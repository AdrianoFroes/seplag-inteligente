"""Ferramenta de minuta individual (RF10). O modelo só redige; quem decide é o analista.

Contrato: redigir(servico, pendencias, achados, campos_presentes, llm=None) -> (texto, modelo_usado)
"""
from inteligencia_artificial.prompts.minuta import SISTEMA, USUARIO, VERSAO


def _modelo_padrao(servico: str, pendencias: list[str], achados) -> str:
    partes = [f"Prezado(a), recebemos sua solicitação sobre {servico}."]
    if pendencias:
        partes.append("Para darmos andamento, precisamos das seguintes informações:\n"
                      + "\n".join(f"- {p}" for p in pendencias))
    if achados:
        t = achados[0][0]
        trecho = t.texto if len(t.texto) <= 400 else t.texto[:400].rsplit(" ", 1)[0] + "…"
        partes.append(f"Orientação conforme {t.titulo} [{t.documento_id}]:\n{trecho}")
    partes.append("Atenciosamente,\nAtendimento SEPLAG Inteligente (protótipo acadêmico)")
    return "\n\n".join(partes)


def redigir(servico: str, pendencias: list[str], achados, campos_presentes: list[str],
            llm=None) -> tuple[str, str | None]:
    if llm is None or not achados:
        return _modelo_padrao(servico, pendencias, achados), None
    contexto = "\n\n".join(f"[{t.documento_id}] {t.titulo}\n{t.texto}" for t, _ in achados)
    mensagens = [("system", SISTEMA),
                 ("human", USUARIO.format(servico=servico, contexto=contexto,
                                          campos=", ".join(campos_presentes) or "nenhum",
                                          pendencias="\n".join(f"- {p}" for p in pendencias) or "nenhuma"))]
    saida = llm.invoke(mensagens)
    return getattr(saida, "content", str(saida)).strip(), getattr(llm, "model_name", "llm") + f" / prompt {VERSAO}"
