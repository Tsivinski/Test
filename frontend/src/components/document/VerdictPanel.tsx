import React, { useState } from 'react';
import './VerdictPanel.css';

export interface Verdict {
  id: number;
  category: string;
  message: string;
  /** Канонический код вердикта (если известен) — для фильтрации дубликатов и подсказок. */
  code?: string;
  severity: 'critical' | 'high' | 'medium' | 'low';
  confidence?: number;
  timestamp?: string;
}

interface VerdictPanelProps {
  verdicts: Verdict[];
  /** Когда список вердиктов пуст, но есть XAI/heatmap — короткое пояснение вместо «не найдены». */
  insightWhenEmpty?: string;
}

export const VerdictPanel: React.FC<VerdictPanelProps> = ({ verdicts, insightWhenEmpty }) => {
  const [filter, setFilter] = useState<'all' | 'critical' | 'high' | 'medium' | 'low'>('all');
  const [searchTerm, setSearchTerm] = useState('');

  const filteredVerdicts = verdicts.filter((verdict) => {
    const matchesFilter = filter === 'all' || verdict.severity === filter;
    const matchesSearch =
      searchTerm === '' ||
      verdict.message.toLowerCase().includes(searchTerm.toLowerCase()) ||
      verdict.category.toLowerCase().includes(searchTerm.toLowerCase());
    return matchesFilter && matchesSearch;
  });

  const getSeverityIcon = (severity: Verdict['severity']): string => {
    switch (severity) {
      case 'critical':
        return '🔴';
      case 'high':
        return '🟠';
      case 'medium':
        return '🟡';
      case 'low':
        return '🟢';
    }
  };

  const getSeverityClass = (severity: Verdict['severity']): string => {
    return `verdict-severity-${severity}`;
  };

  const countBySeverity = (severity: Verdict['severity']) =>
    verdicts.filter((v) => v.severity === severity).length;

  return (
    <div className="verdict-panel-container verdict-panel-selectable">
      <div className="verdict-panel-header">
        <h3 className="verdict-panel-title">Вердикты ({verdicts.length})</h3>
        <div className="verdict-panel-stats">
          <span className="verdict-stat verdict-stat-critical">
            🔴 {countBySeverity('critical')}
          </span>
          <span className="verdict-stat verdict-stat-high">
            🟠 {countBySeverity('high')}
          </span>
          <span className="verdict-stat verdict-stat-medium">
            🟡 {countBySeverity('medium')}
          </span>
          <span className="verdict-stat verdict-stat-low">
            🟢 {countBySeverity('low')}
          </span>
        </div>
      </div>

      <div className="verdict-panel-filters">
        <input
          type="text"
          placeholder="Поиск по вердиктам…"
          className="verdict-search"
          value={searchTerm}
          onChange={(e) => setSearchTerm(e.target.value)}
        />
        <div className="verdict-filter-buttons">
          <button
            className={`filter-btn ${filter === 'all' ? 'filter-btn-active' : ''}`}
            onClick={() => setFilter('all')}
          >
            Все
          </button>
          <button
            className={`filter-btn ${filter === 'critical' ? 'filter-btn-active' : ''}`}
            onClick={() => setFilter('critical')}
          >
            Критично
          </button>
          <button
            className={`filter-btn ${filter === 'high' ? 'filter-btn-active' : ''}`}
            onClick={() => setFilter('high')}
          >
            Высокий
          </button>
          <button
            className={`filter-btn ${filter === 'medium' ? 'filter-btn-active' : ''}`}
            onClick={() => setFilter('medium')}
          >
            Средний
          </button>
          <button
            className={`filter-btn ${filter === 'low' ? 'filter-btn-active' : ''}`}
            onClick={() => setFilter('low')}
          >
            Низкий
          </button>
        </div>
      </div>

      <div className="verdict-panel-list">
        {filteredVerdicts.length === 0 ? (
          verdicts.length === 0 && insightWhenEmpty ? (
            <div className="verdict-empty verdict-empty-insight">{insightWhenEmpty}</div>
          ) : verdicts.length === 0 ? (
            <div className="verdict-empty">Вердикты не найдены</div>
          ) : (
            <div className="verdict-empty">По фильтру или запросу ничего не найдено</div>
          )
        ) : (
          filteredVerdicts.map((verdict) => (
            <div key={verdict.id} className={`verdict-item ${getSeverityClass(verdict.severity)}`}>
              <div className="verdict-item-header">
                <span className="verdict-item-icon">{getSeverityIcon(verdict.severity)}</span>
                <div className="verdict-item-info">
                  <span className="verdict-item-category">{verdict.category}</span>
                  {verdict.code ? (
                    <span className="verdict-item-code" title="Код вердикта в API">
                      {verdict.code}
                    </span>
                  ) : null}
                  {verdict.confidence != null && (
                    <span className="verdict-item-confidence">
                      уверенность {Math.round(verdict.confidence * 100)}%
                    </span>
                  )}
                </div>
              </div>
              <p className="verdict-item-message">{verdict.message}</p>
              {verdict.timestamp && (
                <span className="verdict-item-timestamp">{verdict.timestamp}</span>
              )}
            </div>
          ))
        )}
      </div>
    </div>
  );
};

