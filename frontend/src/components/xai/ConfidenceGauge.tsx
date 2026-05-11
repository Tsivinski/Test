import React from 'react';
import { Doughnut } from 'react-chartjs-2';
import { Chart as ChartJS, ArcElement, Tooltip, Legend } from 'chart.js';
import './ConfidenceGauge.css';

ChartJS.register(ArcElement, Tooltip, Legend);

interface ConfidenceGaugeProps {
  confidence: number; // 0-1
  label?: string;
  size?: number;
}

export const ConfidenceGauge: React.FC<ConfidenceGaugeProps> = ({
  confidence,
  label = 'Оценка уверенности',
  size = 200,
}) => {
  const percentage = Math.round(confidence * 100);

  const getColor = (value: number): string => {
    if (value >= 80) return '#10b981'; // green
    if (value >= 60) return '#f59e0b'; // yellow
    return '#ef4444'; // red
  };

  const color = getColor(percentage);

  const data = {
    datasets: [
      {
        data: [percentage, 100 - percentage],
        backgroundColor: [color, 'rgba(226, 232, 240, 0.3)'],
        borderWidth: 0,
        circumference: 180,
        rotation: 270,
      },
    ],
  };

  const options = {
    responsive: true,
    maintainAspectRatio: true,
    plugins: {
      legend: {
        display: false,
      },
      tooltip: {
        enabled: false,
      },
    },
  };

  return (
    <div className="confidence-gauge-container">
      <h4 className="confidence-gauge-label">{label}</h4>
      <div className="confidence-gauge-chart" style={{ width: size, height: size / 2 }}>
        <Doughnut data={data} options={options} />
        <div className="confidence-gauge-value" style={{ color }}>
          {percentage}%
        </div>
      </div>
      <div className="confidence-gauge-description">
        {percentage >= 80 && (
          <span className="confidence-high">Высокая уверенность</span>
        )}
        {percentage >= 60 && percentage < 80 && (
          <span className="confidence-medium">Средняя уверенность</span>
        )}
        {percentage < 60 && (
          <span className="confidence-low">Низкая уверенность</span>
        )}
      </div>
    </div>
  );
};

