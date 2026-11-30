"""Hipóteses marcadas no protocolo padrão, em rótulos legíveis, a partir das respostas do laudo
(`answers_json`). Os rótulos são os `value` das caixas `hip_*` de `formulario-novo-paciente.html`, na ordem
da tela; um teste confere os dois. A regra é a de `hipotesesParaRelatorio()` no formulário."""

HIPOTESES = {
    "hip_tea": "Transtorno do Espectro Autista – TEA (CID-11 6A02 / CID-10 F84.0 / F84.1 / F84.5 / F84.9)",
    "hip_tdah": "TDAH (CID-11 6A05 / CID-10 F90.0)",
    "hip_di_6a00_0": "Deficiência intelectual leve (CID-11 6A00.0 / CID-10 F70)",
    "hip_di_6a00_1": "Deficiência intelectual moderada (CID-11 6A00.1 / CID-10 F71)",
    "hip_di_6a00_2": "Deficiência intelectual grave (CID-11 6A00.2 / CID-10 F72)",
    "hip_di_6a00_3": "Deficiência intelectual profunda (CID-11 6A00.3 / CID-10 F73)",
    "hip_di_6a00_z": "Deficiência intelectual não especificada (CID-11 6A00.Z / CID-10 F79)",
    "hip_linguagem_6a01_0": "Transtorno dos sons da fala / fonológico (CID-11 6A01.0 / CID-10 F80.0)",
    "hip_linguagem_6a01_21": "Transtorno de linguagem expressiva (CID-11 6A01.21 / CID-10 F80.1)",
    "hip_linguagem_6a01_20": "Transtorno de linguagem receptiva e expressiva (CID-11 6A01.20 / CID-10 F80.2)",
    "hip_linguagem_6a01_22": "Alteração predominantemente pragmática da linguagem (CID-11 6A01.22)",
    "hip_linguagem_6a01_z": "Transtorno de linguagem não especificado (CID-11 6A01.Z / CID-10 F80.9)",
    "hip_ta_6a03_0": "Transtorno específico da leitura / dislexia (CID-11 6A03.0 / CID-10 F81.0)",
    "hip_ta_6a03_1": "Transtorno da expressão escrita (CID-11 6A03.1 / CID-10 F81.1 / F81.8)",
    "hip_ta_6a03_2": "Transtorno da matemática / discalculia (CID-11 6A03.2 / CID-10 F81.2)",
    "hip_ta_6a03_z": "Transtorno da aprendizagem não especificado (CID-11 6A03.Z / CID-10 F81.9)",
    "hip_coordenacao": "Transtorno do desenvolvimento da coordenação motora (CID-11 6A04 / CID-10 F82)",
    "hip_tod": "Transtorno Opositor Desafiador – TOD (CID-11 6C90 / CID-10 F91.3)",
    "hip_conduta": "Transtorno de conduta (CID-11 6C91 / CID-10 F91.x)",
    "hip_tpac": "TPAC – Transtorno do Processamento Auditivo Central",
}

SUBTIPOS = {
    "hip_tea": {
        "hip_tea_6a02_0": "TEA sem deficiência intelectual e linguagem funcional preservada (CID-11 6A02.0 / CID-10 F84.x)",
        "hip_tea_6a02_1": "TEA com deficiência intelectual e linguagem funcional preservada (CID-11 6A02.1 / CID-10 F84.x + F70–F79)",
        "hip_tea_6a02_2": "TEA sem deficiência intelectual e com prejuízo da linguagem funcional (CID-11 6A02.2 / CID-10 F84.x)",
        "hip_tea_6a02_3": "TEA com deficiência intelectual e prejuízo da linguagem funcional (CID-11 6A02.3 / CID-10 F84.x + F70–F79)",
        "hip_tea_6a02_5": "TEA com deficiência intelectual e ausência/quase ausência de linguagem funcional (CID-11 6A02.5 / CID-10 F84.x + F70–F79)",
        "hip_tea_6a02_z": "TEA não especificado (CID-11 6A02.Z / CID-10 F84.9)",
    },
    "hip_tdah": {
        "hip_tdah_6a05_0": "TDAH predominantemente desatento (CID-11 6A05.0 / CID-10 F90.0)",
        "hip_tdah_6a05_1": "TDAH predominantemente hiperativo/impulsivo (CID-11 6A05.1 / CID-10 F90.0)",
        "hip_tdah_6a05_2": "TDAH combinado (CID-11 6A05.2 / CID-10 F90.0)",
    },
}

# Caixas antigas de DI e aprendizagem (sem grau), como em HIPOTESES_ANTIGAS no formulário.
ANTIGAS = {"hip_di": "hip_di_6a00_z", "hip_ta": "hip_ta_6a03_z"}


def hipoteses_marcadas(respostas: dict | None) -> list[str]:
    """O texto livre `hipotesesTexto` (uma por linha) substitui as caixas; senão, cada hipótese marcada, trocada
    pelos subtipos marcados quando houver."""
    respostas = respostas or {}
    livres = [linha.strip() for linha in str(respostas.get("hipotesesTexto") or "").splitlines() if linha.strip()]
    if livres:
        return livres
    marcadas = {chave for chave, valor in respostas.items() if chave.startswith("hip_") and valor}
    for antiga, nova in ANTIGAS.items():
        prefixo = nova[: nova.rindex("_") + 1]
        if antiga in marcadas and not any(chave.startswith(prefixo) for chave in marcadas):
            marcadas.add(nova)
    lista: list[str] = []
    for pai, rotulo in HIPOTESES.items():
        if pai in marcadas:
            subtipos = [r for chave, r in SUBTIPOS.get(pai, {}).items() if chave in marcadas]
            lista.extend(subtipos or [rotulo])
    return lista
