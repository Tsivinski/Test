import type { Verdict } from '../components/document/VerdictPanel';

/** Соответствует серверному VERDICT_SEVERITY (упрощённо для UI). */
const VERDICT_SEVERITY_UI: Record<string, Verdict['severity']> = {
  FAKE_PROOF: 'critical',
  FAKE_PROOF_WRONG_METADATA: 'critical',
  FAKE_PROOF_MODIFIED: 'critical',
  FAKE_PROOF_FONTS_NOT_MATCH: 'high',
  FAKE_PROOF_WRONG_LOGO_POSITION: 'high',
  PROOF_EXISTS: 'high',
  INCORRECT: 'high',
  WRONG_STATUS: 'high',
  UNKNOWN_FILE: 'high',
  WRONG_BYTES: 'high',
  UNKNOWN_PRODUCER: 'medium',
  DATE_NOT_MATCH: 'medium',
  ML_HIGH_FAKE_RISK: 'medium',
};

const FAKE_SUBCODES = new Set([
  'FAKE_PROOF_WRONG_METADATA',
  'FAKE_PROOF_MODIFIED',
  'FAKE_PROOF_FONTS_NOT_MATCH',
  'FAKE_PROOF_WRONG_LOGO_POSITION',
]);

/** Развёрнутое объяснение для вкладки XAI (синхронизировано по смыслу с backend verdict_registry). */
const VERDICT_LONG_RU: Record<string, string> = {
  FAKE_PROOF:
    'Обобщающий код «подделка»: он часто добавляется автоматически, если сработал конкретный подтип (шрифты, слой правок, метаданные и т.д.) или высокий риск по ML. Сам по себе он означает «есть сигналы подделки»; детали смотрите в подтипах ниже и в блоке evidence.',
  FAKE_PROOF_MODIFIED:
    'Парсер/безопасность отметили признаки изменения содержимого PDF (например подозрительный слой текста или структура, нетипичная для «живого» банковского чека). Это не про опечатку в сумме, а про следы редактирования файла.',
  FAKE_PROOF_WRONG_METADATA:
    'Метаданные или producer PDF выглядят нетипично или конфликтуют с содержимым (даты создания/модификации, подозрительный создатель документа). Такие несоответствия часто встречаются у пересобранных или сгенерированных файлов.',
  FAKE_PROOF_FONTS_NOT_MATCH:
    'На странице слишком много различных шрифтов относительно порога для типичного чека, либо набор шрифтов не согласован с ожидаемой вёрсткой. Это эвристика по структуре PDF, а не ошибка OCR.',
  FAKE_PROOF_WRONG_LOGO_POSITION:
    'Высокая «сложность» вёрстки / раскладки блоков относительно порога: возможны лишние или смещённые графические элементы (в т.ч. логотип), что бывает у подложенных или пересобранных макетов.',
  WRONG_BYTES: 'Внутренняя структура PDF содержит аномалии (битый поток, подозрительная структура страниц).',
  UNKNOWN_FILE: 'Файл не PDF или формат не подходит для полной проверки.',
  PROOF_EXISTS: 'В системе уже есть другой документ с тем же хешем файла — возможен повтор загрузки.',
  WRONG_STATUS: 'В тексте чека статус операции не похож на успешно завершённую.',
  DATE_NOT_MATCH: 'Дата или время операции выбиваются из разумных пределов (например слишком далёкое будущее).',
  INCORRECT: 'Извлечённые поля не похожи на банковский чек (мало текста/реквизитов).',
  UNKNOWN_PRODUCER: 'PDF создан неизвестным или нетипичным для банков ПО.',
  ML_HIGH_FAKE_RISK: 'Визуальная ML-модель дала высокий риск подделки; решение может усиливаться правилами по растру и метаданным.',
};

export function severityForVerdictCode(code: string): Verdict['severity'] {
  return VERDICT_SEVERITY_UI[code] || 'medium';
}

export function verdictLongExplainRu(code: string): string | null {
  const c = String(code || '').trim();
  return VERDICT_LONG_RU[c] ?? null;
}

function num(v: unknown): number | null {
  if (typeof v === 'number' && Number.isFinite(v)) return v;
  if (typeof v === 'string' && v.trim() && !Number.isNaN(Number(v))) return Number(v);
  return null;
}

/**
 * Короткие выводы из extraction_summary.evidence для конкретного кода вердикта.
 */
export function evidenceBulletsForVerdict(code: string, evidence: unknown): string[] {
  const bullets: string[] = [];
  if (!evidence || typeof evidence !== 'object') return bullets;
  const ev = evidence as Record<string, unknown>;

  const vis = ev.visual;
  const visNotes =
    vis && typeof vis === 'object' && (vis as Record<string, unknown>).visual_notes
      ? ((vis as Record<string, unknown>).visual_notes as Record<string, unknown>)
      : null;
  const meta = ev.metadata;
  const metaRec = meta && typeof meta === 'object' ? (meta as Record<string, unknown>) : null;
  const flags = metaRec?.flags;
  const flagList = Array.isArray(flags) ? flags : [];

  if (code === 'FAKE_PROOF_MODIFIED' && visNotes?.suspicious_content === true) {
    bullets.push('В evidence.visual: security_data помечен как suspicious_content (признак правок содержимого).');
  }
  if (code === 'FAKE_PROOF_FONTS_NOT_MATCH' && visNotes) {
    const mf = num(visNotes.max_distinct_fonts);
    const thr = num((visNotes.thresholds as Record<string, unknown> | undefined)?.font_count);
    if (mf != null) {
      bullets.push(
        thr != null
          ? `Число различных шрифтов на странице (max): ${mf}, порог эвристики: ${thr}.`
          : `Число различных шрифтов на странице (max): ${mf}.`,
      );
    }
  }
  if (code === 'FAKE_PROOF_WRONG_LOGO_POSITION' && visNotes) {
    const lc = num(visNotes.max_layout_complexity);
    const thr = num((visNotes.thresholds as Record<string, unknown> | undefined)?.layout_complexity);
    if (lc != null) {
      bullets.push(
        thr != null
          ? `Показатель сложности вёрстки (max): ${lc.toFixed(2)}, порог: ${thr}.`
          : `Показатель сложности вёрстки (max): ${lc.toFixed(2)}.`,
      );
    }
  }
  if (code === 'FAKE_PROOF_WRONG_METADATA' && flagList.includes('metadata_tamper')) {
    bullets.push('В evidence.metadata.flags: metadata_tamper (подозрительные метаданные / producer).');
  }
  if (code === 'UNKNOWN_PRODUCER') {
    if (flagList.includes('suspicious_producer')) {
      bullets.push('В evidence.metadata.flags: suspicious_producer.');
    }
    if (flagList.includes('empty_producer')) {
      bullets.push('В evidence.metadata.flags: empty_producer (producer в метаданных пуст).');
    }
  }
  if (code === 'PROOF_EXISTS' && ev.duplicate && typeof ev.duplicate === 'object') {
    const d = ev.duplicate as Record<string, unknown>;
    if (d.match_kind === 'exact' && d.matched_document_id) {
      bullets.push(`Точное совпадение file_hash с документом ${String(d.matched_document_id)}.`);
    }
  }
  if (code === 'WRONG_STATUS' && ev.semantic && typeof ev.semantic === 'object') {
    const st = (ev.semantic as Record<string, unknown>).status_text;
    if (typeof st === 'string' && st.trim()) {
      bullets.push(`Фрагмент статуса из текста: «${st.trim()}».`);
    }
  }
  if (code === 'DATE_NOT_MATCH' && ev.semantic && typeof ev.semantic === 'object') {
    const fd = (ev.semantic as Record<string, unknown>).future_operation_date;
    if (fd) {
      bullets.push(`Отмечена дата операции в будущем: ${String(fd)}.`);
    }
  }

  return bullets;
}

/** Убирает родительский FAKE_PROOF из списка карточек, если уже есть конкретный подтип — смысл раскрыт там. */
export function filterRedundantParentFakeProof(verdicts: Verdict[]): Verdict[] {
  const codes = new Set(
    verdicts.map((v) => (v as Verdict & { code?: string }).code).filter((c): c is string => Boolean(c)),
  );
  const hasSubtype = [...FAKE_SUBCODES].some((c) => codes.has(c));
  if (!hasSubtype) return verdicts;
  return verdicts.filter((v) => {
    const c = (v as Verdict & { code?: string }).code;
    return c !== 'FAKE_PROOF';
  });
}

/** Одинаковые сообщения в одной категории — оставляем более жёсткий severity. */
export function dedupeVerdictsByCategoryAndMessage(verdicts: Verdict[]): Verdict[] {
  const rank: Record<Verdict['severity'], number> = {
    critical: 4,
    high: 3,
    medium: 2,
    low: 1,
  };
  const key = (v: Verdict) => `${v.category}::${v.message.trim().toLowerCase()}`;
  const best = new Map<string, Verdict>();
  for (const v of verdicts) {
    const k = key(v);
    const prev = best.get(k);
    if (!prev || (rank[v.severity] || 0) > (rank[prev.severity] || 0)) {
      best.set(k, v);
    }
  }
  return Array.from(best.values());
}
