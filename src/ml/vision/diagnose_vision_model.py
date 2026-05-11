#!/usr/bin/env python3
"""
Диагностика Vision AI модели для выявления проблем с низкой accuracy (41.83%)
"""

import json
import logging
import os
import sys
from collections import Counter, defaultdict
from pathlib import Path
from typing import Dict, List, Tuple

import numpy as np
import pandas as pd
from sklearn.metrics import confusion_matrix, classification_report

sys.path.append('src')

from src.db import get_conn
from src.config import DB_TYPE

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)
logger = logging.getLogger(__name__)


def load_training_data():
    """Загружает данные для диагностики"""
    conn = get_conn()
    cur = conn.cursor()
    
    if DB_TYPE == 'postgresql':
        cur.execute("""
            SELECT id, file_path, label, features_json, issuer_bank
            FROM checks
            WHERE label IS NOT NULL
            AND file_path IS NOT NULL
            AND file_path != ''
        """)
    else:
        cur.execute("""
            SELECT id, file_path, label, features_json, issuer_bank
            FROM checks
            WHERE label IS NOT NULL
            AND file_path IS NOT NULL
            AND file_path != ''
        """)
    
    rows = cur.fetchall()
    conn.close()
    
    data = []
    for row in rows:
        if DB_TYPE == 'postgresql':
            if hasattr(row, 'keys') and hasattr(row, '__getitem__'):
                # Dict-like объект
                data.append({
                    'id': row['id'],
                    'file_path': row['file_path'],
                    'label': row['label'],
                    'features_json': row['features_json'] if 'features_json' in row.keys() else None,
                    'bank': row['issuer_bank'] if 'issuer_bank' in row.keys() else 'Неизвестно'
                })
            else:
                # Tuple
                data.append({
                    'id': row[0],
                    'file_path': row[1],
                    'label': row[2],
                    'features_json': row[3] if len(row) > 3 else None,
                    'bank': row[4] if len(row) > 4 else 'Неизвестно'
                })
        else:
            # SQLite Row - доступ по ключу, но нет метода .get()
            if hasattr(row, 'keys'):
                # Row объект
                keys = list(row.keys())
                data.append({
                    'id': row['id'],
                    'file_path': row['file_path'],
                    'label': row['label'],
                    'features_json': row['features_json'] if 'features_json' in keys else None,
                    'bank': row['issuer_bank'] if 'issuer_bank' in keys else 'Неизвестно'
                })
            else:
                # Tuple fallback
                data.append({
                    'id': row[0],
                    'file_path': row[1],
                    'label': row[2],
                    'features_json': row[3] if len(row) > 3 else None,
                    'bank': row[4] if len(row) > 4 else 'Неизвестно'
                })
    
    return data


def check_class_imbalance(data: List[Dict]) -> Dict:
    """Проверяет дисбаланс классов"""
    logger.info("Проверка дисбаланса классов...")
    
    labels = [d['label'] for d in data]
    label_counts = Counter(labels)
    
    total = len(labels)
    label_distribution = {k: (v, v/total*100) for k, v in label_counts.items()}
    
    # Проверяем соотношение оригиналов и подделок
    original_count = label_counts.get(1, 0)
    fake_count = label_counts.get(2, 0)
    
    imbalance_ratio = original_count / fake_count if fake_count > 0 else float('inf')
    
    result = {
        'total_samples': total,
        'label_distribution': label_distribution,
        'original_count': original_count,
        'fake_count': fake_count,
        'imbalance_ratio': imbalance_ratio,
        'is_balanced': 0.5 <= imbalance_ratio <= 2.0,
        'recommendation': None
    }
    
    if imbalance_ratio > 2.0:
        result['recommendation'] = f"Сильный дисбаланс: {imbalance_ratio:.2f}x больше оригиналов. Рекомендуется: oversampling подделок, class weights, или сбор больше подделок."
    elif imbalance_ratio < 0.5:
        result['recommendation'] = f"Сильный дисбаланс: {1/imbalance_ratio:.2f}x больше подделок. Рекомендуется: oversampling оригиналов или class weights."
    else:
        result['recommendation'] = "Классы сбалансированы."
    
    return result


def check_data_leakage(data: List[Dict]) -> Dict:
    """Проверяет утечку данных (информация о label в features)"""
    logger.info("Проверка утечки данных...")
    
    leakage_indicators = []
    
    for item in data:
        label = item['label']
        features_json = item.get('features_json')
        
        if not features_json:
            continue
        
        try:
            features = json.loads(features_json) if isinstance(features_json, str) else features_json
            ml_features = features.get('ml_features', {})
            
            # Проверяем прямую утечку (если label явно в features)
            if 'label' in ml_features:
                leakage_indicators.append({
                    'check_id': item['id'],
                    'type': 'direct_label',
                    'value': ml_features['label']
                })
            
            # Проверяем косвенную утечку через security_data
            security_data = features.get('security_data', {})
            if label == 1 and any(security_data.values()):
                # Оригиналы не должны иметь suspicious флаги
                leakage_indicators.append({
                    'check_id': item['id'],
                    'type': 'suspicious_in_original',
                    'security_flags': sum(security_data.values())
                })
            
        except Exception as e:
            logger.warning(f"Error parsing features for check {item['id']}: {e}")
    
    result = {
        'total_checked': len(data),
        'leakage_indicators_count': len(leakage_indicators),
        'leakage_indicators': leakage_indicators[:10],  # Первые 10 примеров
        'has_leakage': len(leakage_indicators) > 0,
        'recommendation': None
    }
    
    if result['has_leakage']:
        result['recommendation'] = f"Обнаружено {len(leakage_indicators)} индикаторов утечки. Необходимо проверить логику извлечения features и убедиться, что label не используется при создании features."
    else:
        result['recommendation'] = "Утечка данных не обнаружена."
    
    return result


def check_bank_split(data: List[Dict]) -> Dict:
    """Проверяет сплит по банкам (data leakage через банки)"""
    logger.info("Проверка сплита по банкам...")
    
    # Группируем по банкам
    bank_data = defaultdict(lambda: {'labels': [], 'count': 0})
    
    for item in data:
        bank = item.get('bank', 'Неизвестно')
        label = item['label']
        bank_data[bank]['labels'].append(label)
        bank_data[bank]['count'] += 1
    
    # Проверяем распределение по банкам
    bank_distribution = {bank: info['count'] for bank, info in bank_data.items()}
    
    # Проверяем, есть ли банки только в одном классе
    single_class_banks = []
    for bank, info in bank_data.items():
        unique_labels = set(info['labels'])
        if len(unique_labels) == 1:
            single_class_banks.append({
                'bank': bank,
                'label': list(unique_labels)[0],
                'count': info['count']
            })
    
    # Проверяем доминирование одного банка
    total = len(data)
    max_bank_share = max(bank_distribution.values()) / total if total > 0 else 0
    
    result = {
        'total_banks': len(bank_data),
        'bank_distribution': dict(sorted(bank_distribution.items(), key=lambda x: x[1], reverse=True)[:10]),
        'single_class_banks': single_class_banks,
        'max_bank_share': max_bank_share,
        'has_issue': len(single_class_banks) > 0 or max_bank_share > 0.5,
        'recommendation': None
    }
    
    recommendations = []
    if len(single_class_banks) > 0:
        recommendations.append(f"Найдено {len(single_class_banks)} банков только с одним классом. Это может привести к data leakage при train/test split.")
    if max_bank_share > 0.5:
        recommendations.append(f"Один банк составляет {max_bank_share*100:.1f}% данных. Рекомендуется stratified split по банкам.")
    
    if recommendations:
        result['recommendation'] = " ".join(recommendations)
    else:
        result['recommendation'] = "Распределение по банкам нормальное. Рекомендуется использовать stratified split по банкам для train/val/test."
    
    return result


def check_label_quality(data: List[Dict]) -> Dict:
    """Проверяет качество разметки"""
    logger.info("Проверка качества разметки...")
    
    # Группируем по файлам (одинаковые файлы должны иметь одинаковые labels)
    file_to_labels = defaultdict(set)
    
    for item in data:
        file_path = item['file_path']
        label = item['label']
        file_to_labels[file_path].add(label)
    
    # Находим файлы с разными labels
    inconsistent_files = []
    for file_path, labels in file_to_labels.items():
        if len(labels) > 1:
            inconsistent_files.append({
                'file_path': file_path,
                'labels': list(labels),
                'count': len(labels)
            })
    
    # Проверяем распределение labels по банкам
    bank_label_distribution = defaultdict(lambda: defaultdict(int))
    for item in data:
        bank = item.get('bank', 'Неизвестно')
        label = item['label']
        bank_label_distribution[bank][label] += 1
    
    # Находим подозрительные паттерны
    suspicious_patterns = []
    for bank, label_dist in bank_label_distribution.items():
        total = sum(label_dist.values())
        if total > 10:  # Только для банков с достаточным количеством данных
            original_ratio = label_dist.get(1, 0) / total
            if original_ratio > 0.95 or original_ratio < 0.05:
                suspicious_patterns.append({
                    'bank': bank,
                    'original_ratio': original_ratio,
                    'total': total,
                    'distribution': dict(label_dist)
                })
    
    result = {
        'total_files': len(file_to_labels),
        'inconsistent_files_count': len(inconsistent_files),
        'inconsistent_files': inconsistent_files[:5],  # Первые 5 примеров
        'suspicious_patterns': suspicious_patterns,
        'has_issues': len(inconsistent_files) > 0 or len(suspicious_patterns) > 0,
        'recommendation': None
    }
    
    recommendations = []
    if len(inconsistent_files) > 0:
        recommendations.append(f"Найдено {len(inconsistent_files)} файлов с разными labels. Необходимо проверить разметку.")
    if len(suspicious_patterns) > 0:
        recommendations.append(f"Найдено {len(suspicious_patterns)} банков с подозрительным распределением labels (все оригиналы или все подделки).")
    
    if recommendations:
        result['recommendation'] = " ".join(recommendations)
    else:
        result['recommendation'] = "Качество разметки хорошее."
    
    return result


def generate_diagnosis_report() -> Dict:
    """Генерирует полный диагностический отчет"""
    logger.info("Загрузка данных для диагностики...")
    
    data = load_training_data()
    
    if len(data) == 0:
        return {
            'error': 'Нет данных для диагностики',
            'recommendation': 'Убедитесь, что в базе есть размеченные чеки (label IS NOT NULL)'
        }
    
    logger.info(f"Загружено {len(data)} примеров для диагностики")
    
    # Выполняем все проверки
    class_imbalance = check_class_imbalance(data)
    data_leakage = check_data_leakage(data)
    bank_split = check_bank_split(data)
    label_quality = check_label_quality(data)
    
    # Формируем итоговый отчет
    report = {
        'summary': {
            'total_samples': len(data),
            'issues_found': sum([
                not class_imbalance['is_balanced'],
                data_leakage['has_leakage'],
                bank_split['has_issue'],
                label_quality['has_issues']
            ])
        },
        'class_imbalance': class_imbalance,
        'data_leakage': data_leakage,
        'bank_split': bank_split,
        'label_quality': label_quality,
        'recommendations': []
    }
    
    # Собираем все рекомендации
    if class_imbalance['recommendation']:
        report['recommendations'].append(f"Дисбаланс классов: {class_imbalance['recommendation']}")
    
    if data_leakage['recommendation']:
        report['recommendations'].append(f"Утечка данных: {data_leakage['recommendation']}")
    
    if bank_split['recommendation']:
        report['recommendations'].append(f"Сплит по банкам: {bank_split['recommendation']}")
    
    if label_quality['recommendation']:
        report['recommendations'].append(f"Качество разметки: {label_quality['recommendation']}")
    
    return report


def print_report(report: Dict):
    """Выводит отчет в читаемом формате"""
    print("=" * 80)
    print("ДИАГНОСТИКА VISION AI МОДЕЛИ")
    print("=" * 80)
    print()
    
    if 'error' in report:
        print(f"ОШИБКА: {report['error']}")
        print(f"Рекомендация: {report.get('recommendation', 'N/A')}")
        return
    
    summary = report['summary']
    print(f"Всего примеров: {summary['total_samples']}")
    print(f"Найдено проблем: {summary['issues_found']}")
    print()
    
    # Дисбаланс классов
    print("-" * 80)
    print("1. ДИСБАЛАНС КЛАССОВ")
    print("-" * 80)
    ci = report['class_imbalance']
    print(f"Оригиналов (label=1): {ci['original_count']} ({ci['original_count']/ci['total_samples']*100:.1f}%)")
    print(f"Подделок (label=2): {ci['fake_count']} ({ci['fake_count']/ci['total_samples']*100:.1f}%)")
    print(f"Соотношение: {ci['imbalance_ratio']:.2f}x")
    print(f"Сбалансировано: {'Да' if ci['is_balanced'] else 'Нет'}")
    print(f"Рекомендация: {ci['recommendation']}")
    print()
    
    # Утечка данных
    print("-" * 80)
    print("2. УТЕЧКА ДАННЫХ")
    print("-" * 80)
    dl = report['data_leakage']
    print(f"Проверено примеров: {dl['total_checked']}")
    print(f"Индикаторов утечки: {dl['leakage_indicators_count']}")
    print(f"Утечка обнаружена: {'Да' if dl['has_leakage'] else 'Нет'}")
    if dl['leakage_indicators']:
        print("Примеры:")
        for indicator in dl['leakage_indicators'][:5]:
            print(f"  - Check {indicator['check_id']}: {indicator['type']}")
    print(f"Рекомендация: {dl['recommendation']}")
    print()
    
    # Сплит по банкам
    print("-" * 80)
    print("3. СПЛИТ ПО БАНКАМ")
    print("-" * 80)
    bs = report['bank_split']
    print(f"Всего банков: {bs['total_banks']}")
    print(f"Максимальная доля одного банка: {bs['max_bank_share']*100:.1f}%")
    print(f"Банков только с одним классом: {len(bs['single_class_banks'])}")
    if bs['single_class_banks']:
        print("Примеры:")
        for bank_info in bs['single_class_banks'][:5]:
            print(f"  - {bank_info['bank']}: только label={bank_info['label']} ({bank_info['count']} примеров)")
    print(f"Рекомендация: {bs['recommendation']}")
    print()
    
    # Качество разметки
    print("-" * 80)
    print("4. КАЧЕСТВО РАЗМЕТКИ")
    print("-" * 80)
    lq = report['label_quality']
    print(f"Всего уникальных файлов: {lq['total_files']}")
    print(f"Файлов с разными labels: {lq['inconsistent_files_count']}")
    print(f"Банков с подозрительными паттернами: {len(lq['suspicious_patterns'])}")
    if lq['suspicious_patterns']:
        print("Примеры:")
        for pattern in lq['suspicious_patterns'][:3]:
            print(f"  - {pattern['bank']}: {pattern['original_ratio']*100:.1f}% оригиналов ({pattern['total']} примеров)")
    print(f"Рекомендация: {lq['recommendation']}")
    print()
    
    # Итоговые рекомендации
    print("=" * 80)
    print("ИТОГОВЫЕ РЕКОМЕНДАЦИИ")
    print("=" * 80)
    for i, rec in enumerate(report['recommendations'], 1):
        print(f"{i}. {rec}")
    print()


def save_report(report: Dict, output_path: str = "docs/reports/vision_ai_diagnosis.md"):
    """Сохраняет отчет в Markdown файл"""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)
    
    with open(output_path, 'w', encoding='utf-8') as f:
        f.write("# Vision AI Model Diagnosis Report\n\n")
        f.write(f"**Дата:** {pd.Timestamp.now().strftime('%Y-%m-%d %H:%M:%S')}\n\n")
        
        if 'error' in report:
            f.write(f"## Ошибка\n\n{report['error']}\n")
            return
        
        summary = report['summary']
        f.write(f"## Summary\n\n")
        f.write(f"- Всего примеров: {summary['total_samples']}\n")
        f.write(f"- Найдено проблем: {summary['issues_found']}\n\n")
        
        # Детальные результаты
        f.write("## Детальные результаты\n\n")
        
        f.write("### 1. Дисбаланс классов\n\n")
        ci = report['class_imbalance']
        f.write(f"- Оригиналов: {ci['original_count']} ({ci['original_count']/ci['total_samples']*100:.1f}%)\n")
        f.write(f"- Подделок: {ci['fake_count']} ({ci['fake_count']/ci['total_samples']*100:.1f}%)\n")
        f.write(f"- Соотношение: {ci['imbalance_ratio']:.2f}x\n")
        f.write(f"- **Рекомендация:** {ci['recommendation']}\n\n")
        
        f.write("### 2. Утечка данных\n\n")
        dl = report['data_leakage']
        f.write(f"- Индикаторов утечки: {dl['leakage_indicators_count']}\n")
        f.write(f"- **Рекомендация:** {dl['recommendation']}\n\n")
        
        f.write("### 3. Сплит по банкам\n\n")
        bs = report['bank_split']
        f.write(f"- Всего банков: {bs['total_banks']}\n")
        f.write(f"- Максимальная доля: {bs['max_bank_share']*100:.1f}%\n")
        f.write(f"- **Рекомендация:** {bs['recommendation']}\n\n")
        
        f.write("### 4. Качество разметки\n\n")
        lq = report['label_quality']
        f.write(f"- Несогласованных файлов: {lq['inconsistent_files_count']}\n")
        f.write(f"- **Рекомендация:** {lq['recommendation']}\n\n")
        
        f.write("## Итоговые рекомендации\n\n")
        for i, rec in enumerate(report['recommendations'], 1):
            f.write(f"{i}. {rec}\n")
        f.write("\n")


if __name__ == "__main__":
    try:
        report = generate_diagnosis_report()
        print_report(report)
        save_report(report)
        logger.info("Диагностика завершена. Отчет сохранен в docs/reports/vision_ai_diagnosis.md")
    except Exception as e:
        logger.error(f"Ошибка диагностики: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
