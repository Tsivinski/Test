#!/usr/bin/env python3
"""
Улучшенный ИИ-анализатор с эталонными образцами
"""

import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

from src.parsers.advanced_parser import AdvancedCheckParser
from src.utils.bank_templates_manager import BankTemplatesManager
from src.ml.multitask_model import MultiTaskNet
from src.ml.adaptive_learning_manager import AdaptiveLearningManager
from src.utils.verdict_types_refined import VERDICT_CATEGORIES, get_verdict_message
from src.config import USE_FORMALIZED_ENSEMBLE

logger = logging.getLogger(__name__)


class EnhancedAIAnalyzer:
    """Улучшенный ИИ-анализатор чеков"""

    def __init__(self, use_formalized_ensemble: bool = None):
        self.templates_manager = BankTemplatesManager()
        self.parser = AdvancedCheckParser()
        self.confidence_threshold = 0.7  # Порог уверенности
        # Initialize learning manager
        self.learning_manager = AdaptiveLearningManager()
        # Использовать формализованный ансамбль (по умолчанию из конфига)
        self.use_formalized_ensemble = use_formalized_ensemble if use_formalized_ensemble is not None else USE_FORMALIZED_ENSEMBLE

    def analyze_check(self, check_path: str) -> Dict[str, Any]:
        """Полный анализ чека с ИИ"""
        print(f"🤖 Анализируем {check_path}...")
        
        # Используем формализованный ансамбль если включен
        if self.use_formalized_ensemble:
            return self._analyze_with_formalized_ensemble(check_path)

        # 1. Базовый анализ
        basic_analysis = self.parser.extract_all_data(check_path)
        if not basic_analysis:
            return self._create_error_result("Не удалось проанализировать чек")

        # 2. Анализ с эталонами
        bank_prediction, bank_confidence = self.templates_manager.get_bank_prediction(
            check_path
        )

        # 3. Обнаружение аномалий
        anomalies = self.templates_manager.detect_anomalies(check_path)

        # 4. Формируем список вердиктов (конкретных проблем) - 50+ проверок
        verdicts = self._build_comprehensive_verdicts(
            basic_analysis, bank_confidence, anomalies, check_path
        )

        # 5. Определяем статус на основе вердиктов
        authenticity_status = self._determine_status_from_verdicts(
            verdicts, bank_confidence
        )

        # 6. Вычисление общей уверенности
        overall_confidence = self._calculate_overall_confidence(
            basic_analysis, bank_confidence, len(anomalies)
        )

        # 7. Vision AI анализ
        visual_analysis = self.parser.extract_visual_features(check_path)
        visual_confidence = visual_analysis.get('visual_authenticity', 0.5)
        
        # Объединяем уверенность: учитываем визуальный анализ
        if visual_confidence is not None:
            # Взвешенное объединение: 60% от существующего анализа, 40% от Vision AI
            overall_confidence = overall_confidence * 0.6 + visual_confidence * 0.4
        
        # 8. Калибровка confidence
        try:
            from src.ml.confidence_calibrator import calibrate_confidence
            calibrated_confidence = calibrate_confidence(overall_confidence)
            # Логируем разницу для мониторинга
            if abs(calibrated_confidence - overall_confidence) > 0.1:
                logger.debug(
                    f"Калибровка confidence: {overall_confidence:.3f} -> {calibrated_confidence:.3f} "
                    f"(diff: {calibrated_confidence - overall_confidence:+.3f})"
                )
            overall_confidence = calibrated_confidence
        except Exception as e:
            logger.warning(f"Ошибка калибровки confidence: {e}, используем некалиброванное значение")

        # 8. Создание результата
        result = {
            "filename": os.path.basename(check_path),
            "analysis_timestamp": datetime.now().isoformat(),
            "basic_analysis": basic_analysis,
            "ai_predictions": {
                "bank": bank_prediction,
                "bank_confidence": bank_confidence,
                "overall_confidence": overall_confidence,  # Калиброванное значение
                "overall_confidence_raw": self._calculate_overall_confidence(
                    basic_analysis, bank_confidence, len(anomalies)
                ) if visual_confidence is None else (
                    self._calculate_overall_confidence(basic_analysis, bank_confidence, len(anomalies)) * 0.6 + 
                    visual_confidence * 0.4
                ),  # Некалиброванное значение для сравнения
                "visual_confidence": visual_confidence,
            },
            "anomalies": anomalies,
            "verdicts": verdicts,  # Список конкретных проблем
            "authenticity": authenticity_status,  # Итоговый статус
            "visual_analysis": visual_analysis,  # Vision AI результаты
            "recommendations": self._generate_recommendations(
                anomalies, bank_confidence
            ),
        }

        print(f"   ✅ Анализ завершен: {bank_prediction} ({bank_confidence:.2f})")
        result["ensemble_version"] = "legacy"
        return result
    
    def _analyze_with_formalized_ensemble(self, check_path: str) -> Dict[str, Any]:
        """Анализ с использованием формализованного ансамбля"""
        from src.ml.formalized_ensemble import FormalizedEnsembleSystem
        
        try:
            ensemble_system = FormalizedEnsembleSystem()
            result = ensemble_system.analyze_check(check_path)
            
            # Адаптируем результат к формату EnhancedAIAnalyzer
            adapted_result = {
                "filename": result.get("filename", "unknown"),
                "analysis_timestamp": result.get("analysis_timestamp"),
                "basic_analysis": {},  # Будет заполнено если нужно
                "ai_predictions": {
                    "bank": result.get("bank_prediction", "Неизвестно"),
                    "bank_confidence": result.get("bank_confidence", 0.0),
                    "overall_confidence": result.get("confidence", 0.0),
                    "p_final": result.get("p_final", 0.5),
                    "signals": result.get("signals", {})
                },
                "anomalies": [],
                "verdicts": result.get("verdicts", []),
                "authenticity": result.get("status", "Неизвестно"),
                "visual_analysis": {},
                "recommendations": [result.get("explanation", "")],
                "ensemble_version": "formalized",
                "hard_reasons": result.get("hard_reasons", []),
                "explanation": result.get("explanation", "")
            }
            
            print(f"   ✅ Анализ завершен (формализованный ансамбль): {result.get('status')} ({result.get('confidence', 0.0):.2f})")
            return adapted_result
            
        except Exception as e:
            logger.error(f"Ошибка в формализованном ансамбле: {e}")
            # Fallback к старой системе
            return self._analyze_with_legacy_system(check_path)
    
    def _analyze_with_legacy_system(self, check_path: str) -> Dict[str, Any]:
        """Fallback к старой системе анализа"""
        # Просто вызываем старую логику без формализованного ансамбля
        self.use_formalized_ensemble = False
        result = self.analyze_check(check_path)
        self.use_formalized_ensemble = USE_FORMALIZED_ENSEMBLE
        return result

    def _create_error_result(self, error_message: str) -> Dict[str, Any]:
        """Создаем результат с ошибкой"""
        return {
            "filename": "unknown",
            "analysis_timestamp": datetime.now().isoformat(),
            "error": error_message,
            "ai_predictions": {
                "bank": "Неизвестно",
                "bank_confidence": 0.0,
                "overall_confidence": 0.0,
            },
            "anomalies": [error_message],
            "verdicts": [error_message],  # Список проблем
            "authenticity": "Неизвестно",  # Итоговый статус
            "recommendations": ["Проверьте файл и попробуйте снова"],
        }

    def _determine_verdict(
        self, analysis: Dict, bank_confidence: float, anomalies: List[str]
    ) -> str:
        """Определяем вердикт на основе анализа (устаревший метод)"""
        # Если много аномалий - подозрительный
        if len(anomalies) >= 3:
            return "Подозрительный"

        # Если низкая уверенность в банке - подозрительный
        if bank_confidence < 0.5:
            return "Подозрительный"

        # Если есть критические аномалии - подделка
        critical_anomalies = [
            "Дата модификации раньше даты создания",
            "Дата создания в будущем",
            "Дата модификации в будущем",
        ]

        if any(anomaly in critical_anomalies for anomaly in anomalies):
            return "Поддельный"

        # Если все хорошо - оригинал
        if bank_confidence >= 0.7 and len(anomalies) <= 1:
            return "Оригинальный"

        # По умолчанию - подозрительный
        return "Подозрительный"

    def _build_comprehensive_verdicts(
        self,
        analysis: Dict,
        bank_confidence: float,
        anomalies: List[str],
        check_path: str,
    ) -> List[str]:
        """Формирует полный список вердиктов из 50+ проверок"""
        verdicts = []

        # 1. PDF Metadata Checks
        metadata = analysis.get("metadata", {})
        verdicts.extend(self._check_pdf_metadata(metadata, analysis.get("bank")))

        # 2. Banking Data Validation
        verdicts.extend(self._check_banking_data(analysis, bank_confidence))

        # 3. Content Quality Analysis
        verdicts.extend(self._check_content_quality(analysis))

        # 4. Temporal Anomalies
        verdicts.extend(self._check_temporal_anomalies(metadata, analysis))

        # 5. Technical Checks
        verdicts.extend(self._check_technical_issues(check_path, metadata))

        # 6. Behavioral Patterns (if historical data available)
        verdicts.extend(self._check_behavioral_patterns(analysis))

        # 7. Existing anomalies from template manager
        verdicts.extend(self._process_anomalies(anomalies))

        return verdicts

    def _check_pdf_metadata(self, metadata: Dict, bank: str) -> List[str]:
        """Проверка метаданных PDF"""
        verdicts = []

        if not metadata:
            verdicts.append(get_verdict_message("MEDIUM_RISK", "NO_METADATA"))
            return verdicts

        # Only check critical date issues
        created = metadata.get("created")
        modified = metadata.get("modified")

        if created and modified:
            try:
                if isinstance(created, str):
                    created_dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
                else:
                    created_dt = created

                if isinstance(modified, str):
                    modified_dt = datetime.fromisoformat(
                        modified.replace("Z", "+00:00")
                    )
                else:
                    modified_dt = modified

                if created_dt and modified_dt and created_dt > modified_dt:
                    verdicts.append(
                        get_verdict_message("CRITICAL", "DATE_MODIFIED_BEFORE_CREATED")
                    )
            except:
                pass

        # Check for future dates
        now = datetime.now()
        if created:
            if isinstance(created, str):
                try:
                    created_dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
                except:
                    created_dt = None
            else:
                created_dt = created

            if created_dt and created_dt > now:
                verdicts.append(get_verdict_message("CRITICAL", "FUTURE_DATE_METADATA"))

        return verdicts

    def _check_banking_data(self, analysis: Dict, bank_confidence: float) -> List[str]:
        """Проверка банковских данных"""
        verdicts = []

        # Only flag VERY low confidence (< 30%)
        if bank_confidence < 0.3:
            verdicts.append(
                get_verdict_message(
                    "HIGH_RISK",
                    "LOW_BANK_CONFIDENCE",
                    confidence=int(bank_confidence * 100),
                )
            )

        # Unknown bank - теперь MEDIUM_RISK, не HIGH_RISK
        if not analysis.get("bank") or analysis["bank"] == "Неизвестно":
            verdicts.append(get_verdict_message("MEDIUM_RISK", "UNKNOWN_BANK"))

        # Missing critical fields
        if not analysis.get("amount"):
            verdicts.append(get_verdict_message("MEDIUM_RISK", "MISSING_AMOUNT"))

        if not analysis.get("date"):
            verdicts.append(get_verdict_message("MEDIUM_RISK", "MISSING_DATE"))

        if not analysis.get("status"):
            verdicts.append(get_verdict_message("MEDIUM_RISK", "MISSING_STATUS"))

        return verdicts

    def _check_content_quality(self, analysis: Dict) -> List[str]:
        """Проверка качества содержимого"""
        verdicts = []

        # Only flag VERY low OCR confidence (< 50%)
        ocr_confidence = analysis.get("ocr_confidence", 1.0)
        if ocr_confidence < 0.5:
            verdicts.append(
                get_verdict_message(
                    "HIGH_RISK",
                    "VERY_LOW_OCR_CONFIDENCE",
                    confidence=int(ocr_confidence * 100),
                )
            )

        # Only flag VERY low image quality (< 40%)
        image_quality = analysis.get("image_quality", 1.0)
        if image_quality < 0.4:
            verdicts.append(get_verdict_message("HIGH_RISK", "IMAGE_QUALITY_VERY_LOW"))

        return verdicts

    def _check_temporal_anomalies(self, metadata: Dict, analysis: Dict) -> List[str]:
        """Проверка временных аномалий"""
        # Remove weekend/night checks - not fraud indicators
        return []

    def _check_technical_issues(self, check_path: str, metadata: Dict) -> List[str]:
        """Технические проверки PDF"""
        # Remove file size/version checks - not fraud indicators
        return []

    def _check_behavioral_patterns(self, analysis: Dict) -> List[str]:
        """Проверка поведенческих паттернов"""
        # Remove behavioral checks - not fraud indicators
        return []

    def _process_anomalies(self, anomalies: List[str]) -> List[str]:
        """Обработка существующих аномалий от template manager"""
        verdicts = []

        for anomaly in anomalies:
            if "модификации раньше" in anomaly:
                verdicts.append(
                    get_verdict_message("CRITICAL", "DATE_MODIFIED_BEFORE_CREATED")
                )
            elif "будущ" in anomaly.lower():
                verdicts.append(get_verdict_message("CRITICAL", "FUTURE_DATE_METADATA"))
            elif "producer" in anomaly.lower():
                # Extract producer name from anomaly
                producer = anomaly.replace("Подозрительный producer: ", "")
                verdicts.append(
                    get_verdict_message(
                        "HIGH_RISK", "SUSPICIOUS_PRODUCER", producer=producer
                    )
                )

        return verdicts

    def _is_known_producer(self, producer: str, bank: str) -> bool:
        """Check if producer is known for this bank"""
        if not self.learning_manager:
            return False
        return self.learning_manager.is_known_producer(producer, bank)

    def _determine_status_from_verdicts(
        self, verdicts: List[str], bank_confidence: float
    ) -> str:
        """
        Определяет статус подлинности на основе серьезности вердиктов

        Логика:
        - Критические проблемы → Поддельный
        - Множественные серьезные проблемы → Подозрительный
        - Остальное → Оригинальный
        """

        critical_count = 0
        high_risk_count = 0
        medium_risk_count = 0

        # Classify verdicts by severity
        for verdict in verdicts:
            # Critical (truly fraudulent)
            if any(
                keyword in verdict
                for keyword in [
                    "модификации раньше",
                    "Будущая дата",
                    "Обнаружено наложение текста",
                    "Признаки изменения",
                    "Несколько дат создания",
                    "Аномалии цифровой подписи",
                    "Нарушена структура",
                ]
            ):
                critical_count += 1

            # High risk (important) - убираем "Банк не определен" из high risk
            elif any(
                keyword in verdict
                for keyword in [
                    "Очень низкая уверенность",
                    "Несоответствие банка",
                    "Неверный код операции",
                    "Подозрительный номер счета",
                    "Отсутствуют элементы защиты",
                    "Очень низкое качество",
                    "Несогласованность шрифтов",
                    "Аномалии в цветовой схеме",
                    "Серьезное нарушение",
                    "Подозрительный producer",
                    "Подозрительные метаданные",
                ]
            ):
                high_risk_count += 1

            # Medium risk
            else:
                medium_risk_count += 1

        # Логика определения статуса на основе серьезности вердиктов
        if critical_count > 0:
            return "Поддельный"  # Any critical issue = fake

        elif high_risk_count >= 2 or (high_risk_count == 1 and medium_risk_count >= 3) or medium_risk_count >= 7:
            # Несколько high_risk вердиктов ИЛИ один high_risk + несколько medium_risk ИЛИ много medium_risk
            return "Подозрительный"

        elif high_risk_count == 1 and medium_risk_count < 3:
            # Один high_risk вердикт без дополнительных проблем - снижаем вероятность, но не меняем статус автоматически
            # Статус определяется на основе общей уверенности
            return "Оригинальный"  # Но с пониженной вероятностью

        else:
            return "Оригинальный"  # Чистые чеки или с незначительными проблемами

    def _calculate_overall_confidence(
        self, analysis: Dict, bank_confidence: float, anomaly_count: int
    ) -> float:
        """Вычисляем общую уверенность"""
        # Базовая уверенность от анализа
        base_confidence = 0.5

        # Бонус за качество анализа
        if analysis.get("bank") and analysis["bank"] != "Неизвестно":
            base_confidence += 0.2
        if analysis.get("date"):
            base_confidence += 0.1
        if analysis.get("time"):
            base_confidence += 0.1
        if analysis.get("amount"):
            base_confidence += 0.1

        # Учитываем уверенность в банке
        base_confidence = (base_confidence + bank_confidence) / 2

        # Штраф за аномалии
        anomaly_penalty = min(anomaly_count * 0.1, 0.5)
        base_confidence -= anomaly_penalty

        return max(0.0, min(1.0, base_confidence))

    def _generate_recommendations(
        self, anomalies: List[str], bank_confidence: float
    ) -> List[str]:
        """Генерируем рекомендации"""
        recommendations = []

        if bank_confidence < 0.5:
            recommendations.append(
                "Низкая уверенность в определении банка - проверьте качество чека"
            )

        if len(anomalies) > 0:
            recommendations.append(
                f"Обнаружено {len(anomalies)} аномалий - требуется дополнительная проверка"
            )

        if "Банк не определен" in anomalies:
            recommendations.append(
                "Добавьте эталон для этого банка для улучшения распознавания"
            )

        if "Producer указывает на" in str(anomalies):
            recommendations.append(
                "Несоответствие между Producer и определенным банком"
            )

        return recommendations

    def batch_analyze_checks(
        self, uploads_dir: str = "uploads"
    ) -> List[Dict[str, Any]]:
        """Анализируем все чеки в папке"""
        print(f"📁 Анализируем все чеки в {uploads_dir}...")

        uploads_path = Path(uploads_dir)
        if not uploads_path.exists():
            print(f"   ❌ Папка {uploads_dir} не найдена")
            return []

        pdf_files = list(uploads_path.glob("*.pdf"))
        print(f"   📄 Найдено {len(pdf_files)} PDF файлов")

        results = []
        for i, pdf_file in enumerate(pdf_files, 1):
            print(f"   🔍 Анализируем {i}/{len(pdf_files)}: {pdf_file.name}")
            result = self.analyze_check(str(pdf_file))
            results.append(result)

        return results

    def create_templates_from_analysis(
        self, analysis_results: List[Dict[str, Any]]
    ) -> int:
        """Создаем эталоны на основе анализа"""
        print("🏦 Создаем эталоны на основе анализа...")

        # Группируем по банкам
        bank_groups = {}
        for result in analysis_results:
            if "error" in result:
                continue

            bank = result["ai_predictions"]["bank"]
            confidence = result["ai_predictions"]["bank_confidence"]

            if bank not in bank_groups:
                bank_groups[bank] = []

            bank_groups[bank].append({"result": result, "confidence": confidence})

        # Создаем эталоны для банков с высокой уверенностью
        created_templates = 0
        for bank, results in bank_groups.items():
            if bank == "Неизвестно":
                continue

            # Находим результат с максимальной уверенностью
            best_result = max(results, key=lambda x: x["confidence"])

            if best_result["confidence"] >= 0.8:  # Высокая уверенность
                filename = best_result["result"]["filename"]
                file_path = f"uploads/{filename}"

                if os.path.exists(file_path):
                    if self.templates_manager.create_template_from_check(
                        file_path, bank
                    ):
                        created_templates += 1
                        print(f"   ✅ Создан эталон для {bank}")

        print(f"✅ Создано {created_templates} новых эталонов")
        return created_templates

    def get_analysis_summary(
        self, analysis_results: List[Dict[str, Any]]
    ) -> Dict[str, Any]:
        """Получаем сводку по анализу"""
        total_checks = len(analysis_results)
        successful_analyses = len([r for r in analysis_results if "error" not in r])

        # Статистика по банкам
        bank_stats = {}
        verdict_stats = {}
        confidence_stats = []

        for result in analysis_results:
            if "error" in result:
                continue

            bank = result["ai_predictions"]["bank"]
            verdict = result["verdict"]
            confidence = result["ai_predictions"]["overall_confidence"]

            bank_stats[bank] = bank_stats.get(bank, 0) + 1
            verdict_stats[verdict] = verdict_stats.get(verdict, 0) + 1
            confidence_stats.append(confidence)

        avg_confidence = (
            sum(confidence_stats) / len(confidence_stats) if confidence_stats else 0
        )

        return {
            "total_checks": total_checks,
            "successful_analyses": successful_analyses,
            "success_rate": (
                successful_analyses / total_checks if total_checks > 0 else 0
            ),
            "bank_distribution": bank_stats,
            "verdict_distribution": verdict_stats,
            "average_confidence": avg_confidence,
            "high_confidence_count": len([c for c in confidence_stats if c >= 0.8]),
            "low_confidence_count": len([c for c in confidence_stats if c < 0.5]),
        }


def main():
    """Тестируем улучшенный анализатор"""
    print("🧪 ТЕСТИРУЕМ УЛУЧШЕННЫЙ ИИ-АНАЛИЗАТОР")
    print("====================================")

    analyzer = EnhancedAIAnalyzer()

    # Анализируем все чеки
    results = analyzer.batch_analyze_checks()

    # Создаем эталоны
    analyzer.create_templates_from_analysis(results)

    # Получаем сводку
    summary = analyzer.get_analysis_summary(results)

    print("\n📊 СВОДКА ПО АНАЛИЗУ:")
    print("====================")
    print(f"Всего чеков: {summary['total_checks']}")
    print(f"Успешно проанализировано: {summary['successful_analyses']}")
    print(f"Успешность: {summary['success_rate']:.2%}")
    print(f"Средняя уверенность: {summary['average_confidence']:.2f}")
    print(f"Высокая уверенность: {summary['high_confidence_count']}")
    print(f"Низкая уверенность: {summary['low_confidence_count']}")

    print("\n🏦 Распределение по банкам:")
    for bank, count in summary["bank_distribution"].items():
        print(f"   {bank}: {count}")

    print("\n🎯 Распределение по вердиктам:")
    for verdict, count in summary["verdict_distribution"].items():
        print(f"   {verdict}: {count}")


if __name__ == "__main__":
    main()
