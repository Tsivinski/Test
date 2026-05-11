import React from 'react';
import { Bar } from 'react-chartjs-2';
import {
  Chart as ChartJS,
  CategoryScale,
  LinearScale,
  BarElement,
  Title,
  Tooltip,
  Legend,
} from 'chart.js';
import './FeatureImportance.css';

ChartJS.register(CategoryScale, LinearScale, BarElement, Title, Tooltip, Legend);

interface Feature {
  name: string;
  importance: number;
}

interface FeatureImportanceProps {
  features: Feature[];
  title?: string;
}

export const FeatureImportance: React.FC<FeatureImportanceProps> = ({
  features,
  title = 'Важность признаков',
}) => {
  const sortedFeatures = [...features].sort((a, b) => b.importance - a.importance).slice(0, 10);

  const data = {
    labels: sortedFeatures.map((f) => f.name),
    datasets: [
      {
        label: 'Важность',
        data: sortedFeatures.map((f) => f.importance * 100),
        backgroundColor: 'rgba(59, 130, 246, 0.8)',
        borderColor: 'rgba(59, 130, 246, 1)',
        borderWidth: 1,
      },
    ],
  };

  const options = {
    indexAxis: 'y' as const,
    responsive: true,
    maintainAspectRatio: false,
    plugins: {
      legend: {
        display: false,
      },
      title: {
        display: false,
      },
      tooltip: {
        callbacks: {
          label: function (context: any) {
            return `Важность: ${context.parsed.x.toFixed(1)}%`;
          },
        },
      },
    },
    scales: {
      x: {
        beginAtZero: true,
        max: 100,
        ticks: {
          callback: function (value: any) {
            return value + '%';
          },
        },
      },
    },
  };

  return (
    <div className="feature-importance-container">
      <h3 className="feature-importance-title">{title}</h3>
      <div className="feature-importance-chart">
        <Bar data={data} options={options} />
      </div>
      <p className="feature-importance-note">
        Показаны 10 признаков, которые сильнее всего повлияли на решение модели
      </p>
    </div>
  );
};

