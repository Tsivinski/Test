"""Персонализированные пояснения вердиктов для extraction_summary (по evidence и parsed)."""
from __future__ import annotations

from typing import Any

from src.verification.verdict_registry import VerdictCode, verdict_message_ru

_FAKE_SUB = frozenset(
    {
        VerdictCode.FAKE_PROOF_WRONG_METADATA.value,
        VerdictCode.FAKE_PROOF_MODIFIED.value,
        VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value,
        VerdictCode.FAKE_PROOF_WRONG_LOGO_POSITION.value,
    }
)

_SUBTYPE_RU: dict[str, str] = {
    VerdictCode.FAKE_PROOF_WRONG_METADATA.value: "подозрительные метаданные или producer PDF",
    VerdictCode.FAKE_PROOF_MODIFIED.value: "следы правок текстового слоя или структуры файла",
    VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value: "слишком много разных шрифтов на странице",
    VerdictCode.FAKE_PROOF_WRONG_LOGO_POSITION.value: "нетипичное расположение логотипа и блоков вёрстки",
}


def _num(v: Any) -> float | None:
    if isinstance(v, bool):
        return None
    if isinstance(v, (int, float)) and not isinstance(v, bool):
        return float(v)
    if isinstance(v, str) and v.strip():
        try:
            return float(v)
        except ValueError:
            return None
    return None


def _explain_parts(
    code: str,
    evidence: dict[str, Any],
    parsed: dict[str, Any],
    verdict_set: set[str],
) -> tuple[str | None, list[str], list[str], list[str]]:
    """
    Возвращает (краткое резюме «почему этот вердикт на этом чеке», бытовые буллеты,
    технические строки для поддержки, источники слоя).
    """
    summary: str | None = None
    human: list[str] = []
    debug: list[str] = []
    sources: list[str] = []

    vis = evidence.get("visual") if isinstance(evidence.get("visual"), dict) else {}
    notes = vis.get("visual_notes") if isinstance(vis.get("visual_notes"), dict) else {}
    meta = evidence.get("metadata") if isinstance(evidence.get("metadata"), dict) else {}
    flags = meta.get("flags")
    flag_list = list(flags) if isinstance(flags, list) else []

    dup = evidence.get("duplicate") if isinstance(evidence.get("duplicate"), dict) else {}
    sem = evidence.get("semantic") if isinstance(evidence.get("semantic"), dict) else {}
    ing = evidence.get("ingest") if isinstance(evidence.get("ingest"), dict) else {}
    par = evidence.get("parse") if isinstance(evidence.get("parse"), dict) else {}

    if code == VerdictCode.FAKE_PROOF.value:
        summary = (
            "На этом файле сработали общие правила «подделка»: ниже перечислены конкретные сигналы "
            "именно по этому чеку."
        )
        sub_hit = sorted(x for x in _FAKE_SUB if x in verdict_set)
        if sub_hit:
            ru_parts = [_SUBTYPE_RU.get(x, x) for x in sub_hit]
            human.append(
                "Дополнительно зафиксированы признаки: " + "; ".join(ru_parts) + "."
            )
            debug.append("Подтипы вердиктов: " + ", ".join(sub_hit))
            sources.append("verdict_fusion")
        ml = vis.get("ml_layer") if isinstance(vis.get("ml_layer"), dict) else {}
        fr = _num(ml.get("fake_risk"))
        if fr is not None and ml.get("enabled"):
            pct = max(0, min(100, int(round(fr * 100))))
            human.append(
                f"Визуальная модель оценила риск подделки примерно в {pct}% "
                f"(это не вероятность от банка, а внутренний скоринг проверки)."
            )
            debug.append(
                f"fake_risk={fr} backend={ml.get('backend', '—')} enabled={ml.get('enabled')}"
            )
            sources.append("visual_ml")

    if code == VerdictCode.FAKE_PROOF_MODIFIED.value and notes.get("suspicious_content") is True:
        summary = (
            "В этом PDF обнаружены признаки правок текстового слоя или структуры — для «живой» "
            "банковской квитанции это нетипично."
        )
        human.append(
            "Анализ структуры и слоёв показал несоответствие ожидаемому шаблону выдачи банка."
        )
        debug.append("visual_notes.suspicious_content=true")
        sources.append("visual_forensics")

    if code == VerdictCode.FAKE_PROOF_FONTS_NOT_MATCH.value:
        mf = _num(notes.get("max_distinct_fonts"))
        thr = _num((notes.get("thresholds") or {}).get("font_count")) if isinstance(notes.get("thresholds"), dict) else None
        if mf is not None:
            summary = (
                "На странице слишком много разных шрифтов по сравнению с тем, что обычно бывает "
                "у шаблонных банковских чеков."
            )
            if thr is not None:
                human.append(
                    f"Пиковое число различных шрифтов — {int(mf)}, порог проверки — {int(thr)}."
                )
                debug.append(f"max_distinct_fonts={int(mf)} threshold.font_count={int(thr)}")
            else:
                human.append(f"Пиковое число различных шрифтов на странице — {int(mf)}.")
                debug.append(f"max_distinct_fonts={int(mf)}")
            sources.append("visual_forensics")

    if code == VerdictCode.FAKE_PROOF_WRONG_LOGO_POSITION.value:
        lc = _num(notes.get("max_layout_complexity"))
        thr = _num((notes.get("thresholds") or {}).get("layout_complexity")) if isinstance(notes.get("thresholds"), dict) else None
        if lc is not None:
            summary = (
                "Расположение логотипа и блоков на странице выбивается из типичного шаблона "
                "банковской квитанции."
            )
            if thr is not None:
                human.append(
                    f"Показатель «сложность вёрстки» до {lc:.2f} при пороге {thr:.2f}."
                )
                debug.append(f"max_layout_complexity={lc:.4f} threshold.layout_complexity={thr:.4f}")
            else:
                human.append(f"Показатель «сложность вёрстки» до {lc:.2f}.")
                debug.append(f"max_layout_complexity={lc:.4f}")
            sources.append("visual_forensics")

    if code == VerdictCode.FAKE_PROOF_WRONG_METADATA.value:
        if "metadata_tamper" in flag_list:
            if summary is None:
                summary = "В метаданных PDF есть признаки, которые часто встречаются при пересборке или правке файла."
            human.append("Сработала проверка метаданных: даты создания/модификации или producer выглядят подозрительно.")
            debug.append("metadata.flags: metadata_tamper")
            sources.append("metadata_stage")
        prod = (meta.get("metadata") or {}).get("producer") if isinstance(meta.get("metadata"), dict) else None
        if isinstance(prod, str) and prod.strip():
            human.append(f"В поле producer PDF указано: «{prod.strip()[:120]}».")
            debug.append(f"metadata.producer={prod.strip()[:200]!r}")
            sources.append("metadata_stage")

    if code == VerdictCode.UNKNOWN_PRODUCER.value:
        if "suspicious_producer" in flag_list:
            summary = summary or "Программа, которой создан PDF, не похожа на типичный набор банковских систем."
            human.append("Producer в метаданных помечен как нетипичный для банковских квитанций.")
            debug.append("metadata.flags: suspicious_producer")
            sources.append("metadata_stage")
        if "empty_producer" in flag_list:
            human.append("Поле producer в метаданных пустое — для части банков это бывает, но флаг учтён в проверке.")
            debug.append("metadata.flags: empty_producer")
            sources.append("metadata_stage")

    if code == VerdictCode.PROOF_EXISTS.value and dup.get("match_kind") == "exact":
        mid = dup.get("matched_document_id")
        if mid:
            summary = "Этот файл уже встречался в системе — совпал хеш содержимого с другой загрузкой."
            human.append("Найдено точное совпадение по содержимому файла с ранее загруженным документом.")
            debug.append(f"duplicate.match_kind=exact matched_document_id={mid}")
            sources.append("duplicate_stage")

    if code == VerdictCode.WRONG_STATUS.value:
        st = sem.get("status_text")
        if isinstance(st, str) and st.strip():
            summary = "По тексту чека статус операции не выглядит как успешное завершение."
            human.append(f"В тексте распознан фрагмент статуса: «{st.strip()[:200]}».")
            debug.append(f"semantic.status_text={st.strip()[:240]!r}")
            sources.append("semantic_stage")

    if code == VerdictCode.DATE_NOT_MATCH.value:
        fd = sem.get("future_operation_date")
        if fd:
            summary = "Дата или время операции в чеке выглядят логически невозможными."
            human.append(f"Отмечена дата операции в будущем или некорректный календарный контекст: {fd}.")
            debug.append(f"semantic.future_operation_date={fd!r}")
            sources.append("semantic_stage")

    if code == VerdictCode.INCORRECT.value:
        td = parsed.get("text_data") if isinstance(parsed.get("text_data"), dict) else {}
        ft = td.get("full_text")
        if isinstance(ft, str):
            ln = len(ft.strip())
            summary = "Извлечённый текст мало похож на нормальную банковскую квитанцию по объёму и структуре."
            human.append(f"Длина извлечённого текста — {ln} символов (ниже ожидаемого для чека).")
            debug.append(f"text_data.full_text length={ln}")
            sources.append("semantic_stage")

    if code == VerdictCode.UNKNOWN_FILE.value:
        if ing.get("error"):
            summary = "Файл не удалось принять на вход конвейера проверки."
            human.append("При загрузке или открытии файла возникла ошибка формата или доступа.")
            debug.append(f"ingest.error={ing.get('error')!r}")
            sources.append("ingest")
        elif ing.get("reason"):
            human.append("Файл отклонён на этапе приёма (неподдерживаемый тип или ограничение).")
            debug.append(f"ingest.reason={ing.get('reason')!r}")
            sources.append("ingest")

    if code == VerdictCode.WRONG_BYTES.value:
        if par.get("parser_error"):
            summary = summary or "Разбор PDF на уровне байтов/объектов выявил аномалии."
            human.append("Парсер сообщил об ошибке при разборе структуры документа.")
            debug.append(f"parse.parser_error={str(par.get('parser_error'))[:300]!r}")
            sources.append("parse")
        if notes.get("suspicious_structure"):
            human.append("Структура объектов PDF помечена как подозрительная для типичного чека.")
            debug.append("visual_notes.suspicious_structure=true")
            sources.append("visual_forensics")
        se = parsed.get("structure_data") if isinstance(parsed.get("structure_data"), dict) else {}
        if se.get("error"):
            human.append("Дополнительный структурный анализ вернул ошибку при разборе.")
            debug.append(f"structure_data.error={str(se.get('error'))[:300]!r}")
            sources.append("parser")

    if code == VerdictCode.ML_HIGH_FAKE_RISK.value:
        ml = vis.get("ml_layer") if isinstance(vis.get("ml_layer"), dict) else {}
        fr = _num(ml.get("fake_risk"))
        if fr is not None:
            pct = max(0, min(100, int(round(fr * 100))))
            summary = "Визуальная модель дала высокий скоринг риска подделки по растру страницы."
            human.append(
                f"Итоговый скоринг модели — около {pct}% (внутренний показатель, не ответ банка)."
            )
            debug.append(f"fake_risk={fr} (ML_HIGH_FAKE_RISK threshold по визуальному слою)")
            sources.append("visual_ml")

    return summary, human, debug, sources


def build_verdicts_detail_rows(
    unique_sorted: list[str],
    all_verdicts: list[str],
    evidence: dict[str, Any],
    parsed: dict[str, Any],
) -> list[dict[str, Any]]:
    vset = set(all_verdicts)
    rows: list[dict[str, Any]] = []
    for code in unique_sorted:
        summary, human, debug, src = _explain_parts(code, evidence, parsed, vset)
        row: dict[str, Any] = {"code": code, "message_ru": verdict_message_ru(code)}
        if summary:
            row["explain_summary_ru"] = summary
        if human:
            row["explain_bullets"] = human
        if debug:
            row["explain_debug"] = debug
        if src:
            row["explain_sources"] = sorted(set(src))
        rows.append(row)
    return rows
