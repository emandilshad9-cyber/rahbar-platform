"use client";

import { useState, useCallback, useMemo, useEffect } from "react";
import { getGoldHistory } from "@/lib/api";
import type { GoldHistoryResponse, HistoryRange } from "@/types/api";

interface GoldHistoryChartProps {
  onError?: (message: string) => void;
}

const RANGES: { label: string; value: HistoryRange }[] = [
  { label: "1M", value: "1M" },
  { label: "3M", value: "3M" },
  { label: "6M", value: "6M" },
  { label: "1Y", value: "1Y" },
  { label: "ALL", value: "ALL" },
];

export function GoldHistoryChart({ onError }: GoldHistoryChartProps) {
  const [selectedRange, setSelectedRange] = useState<HistoryRange>("3M");
  const [data, setData] = useState<GoldHistoryResponse | null>(null);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMessage, setErrorMessage] = useState<string | null>(null);

  const loadData = useCallback(
    async (range: HistoryRange) => {
      setIsLoading(true);
      setErrorMessage(null);
      try {
        const result = await getGoldHistory(range);
        setData(result);
      } catch (err) {
        const msg = err instanceof Error ? err.message : "Failed to load gold history";
        setErrorMessage(msg);
        onError?.(msg);
      } finally {
        setIsLoading(false);
      }
    },
    [onError]
  );

  const handleRangeChange = (range: HistoryRange) => {
    setSelectedRange(range);
    void loadData(range);
  };

  useEffect(() => {
    void loadData(selectedRange);
  }, [loadData, selectedRange]);

  const chartData = useMemo(() => {
    if (!data || data.points.length === 0) return null;

    const values = data.points.map((p) => parseFloat(p.pkr_per_tola));
    const minValue = Math.min(...values);
    const maxValue = Math.max(...values);
    const range = maxValue - minValue;
    const padding = range * 0.1;

    return {
      points: data.points,
      minValue: minValue - padding,
      maxValue: maxValue + padding,
      range: range + padding * 2,
    };
  }, [data]);

  const svgPath = useMemo(() => {
    if (!chartData) return "";

    const width = 800;
    const height = 300;
    const { points, minValue, range } = chartData;

    const pathPoints = points.map((point, index) => {
      const x = (index / (points.length - 1)) * width;
      const normalizedValue = (parseFloat(point.pkr_per_tola) - minValue) / range;
      const y = height - normalizedValue * height;
      return `${x},${y}`;
    });

    return `M ${pathPoints.join(" L ")}`;
  }, [chartData]);

  const areaPath = useMemo(() => {
    if (!chartData) return "";

    const width = 800;
    const height = 300;
    const { points, minValue, range } = chartData;

    const pathPoints = points.map((point, index) => {
      const x = (index / (points.length - 1)) * width;
      const normalizedValue = (parseFloat(point.pkr_per_tola) - minValue) / range;
      const y = height - normalizedValue * height;
      return `${x},${y}`;
    });

    const firstX = 0;
    const lastX = width;
    return `M ${firstX},${height} L ${pathPoints.join(" L ")} L ${lastX},${height} Z`;
  }, [chartData]);

  if (isLoading) {
    return (
      <div className="rounded-lg border border-gray-200 bg-white p-6">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-gray-900">Gold Price Trend</h2>
          <div className="flex gap-2">
            {RANGES.map((r) => (
              <div
                key={r.value}
                className="h-8 w-12 animate-pulse rounded bg-gray-200"
              />
            ))}
          </div>
        </div>
        <div className="h-80 animate-pulse rounded bg-gray-100" />
      </div>
    );
  }

  if (errorMessage) {
    return (
      <div className="rounded-lg border border-gray-200 bg-white p-6">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-gray-900">Gold Price Trend</h2>
          <div className="flex gap-2">
            {RANGES.map((r) => (
              <button
                key={r.value}
                onClick={() => handleRangeChange(r.value)}
                className={`rounded px-3 py-1 text-sm font-medium transition ${
                  selectedRange === r.value
                    ? "bg-blue-600 text-white"
                    : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                }`}
                type="button"
              >
                {r.label}
              </button>
            ))}
          </div>
        </div>
        <div
          className="flex h-80 flex-col items-center justify-center rounded border border-red-200 bg-red-50 p-6 text-center"
          role="alert"
        >
          <p className="mb-4 text-sm text-red-800">{errorMessage}</p>
          <button
            onClick={() => void loadData(selectedRange)}
            className="rounded bg-red-600 px-4 py-2 text-sm text-white hover:bg-red-700"
            type="button"
          >
            Retry
          </button>
        </div>
      </div>
    );
  }

  if (!data || data.points.length === 0) {
    return (
      <div className="rounded-lg border border-gray-200 bg-white p-6">
        <div className="mb-4 flex items-center justify-between">
          <h2 className="text-lg font-semibold text-gray-900">Gold Price Trend</h2>
          <div className="flex gap-2">
            {RANGES.map((r) => (
              <button
                key={r.value}
                onClick={() => handleRangeChange(r.value)}
                className={`rounded px-3 py-1 text-sm font-medium transition ${
                  selectedRange === r.value
                    ? "bg-blue-600 text-white"
                    : "bg-gray-100 text-gray-700 hover:bg-gray-200"
                }`}
                type="button"
              >
                {r.label}
              </button>
            ))}
          </div>
        </div>
        <div className="flex h-80 items-center justify-center rounded bg-gray-50 text-sm text-gray-600">
          No historical data available for this period
        </div>
      </div>
    );
  }

  return (
    <div className="rounded-lg border border-gray-200 bg-white p-6">
      <div className="mb-4 flex items-center justify-between">
        <div>
          <h2 className="text-lg font-semibold text-gray-900">Gold Price Trend</h2>
          <p className="text-xs text-gray-500">
            {data.count} data points from {data.start_date || "N/A"} to {data.end_date || "N/A"}
          </p>
        </div>
        <div className="flex gap-2">
          {RANGES.map((r) => (
            <button
              key={r.value}
              onClick={() => handleRangeChange(r.value)}
              className={`rounded px-3 py-1 text-sm font-medium transition ${
                selectedRange === r.value
                  ? "bg-blue-600 text-white"
                  : "bg-gray-100 text-gray-700 hover:bg-gray-200"
              }`}
              type="button"
            >
              {r.label}
            </button>
          ))}
        </div>
      </div>

      <div className="relative h-80 w-full overflow-hidden rounded border border-gray-100 bg-gray-50">
        <svg
          viewBox="0 0 800 300"
          preserveAspectRatio="none"
          className="h-full w-full"
          aria-label="Gold price history chart"
        >
          <defs>
            <linearGradient id="areaGradient" x1="0" x2="0" y1="0" y2="1">
              <stop offset="0%" stopColor="rgb(37, 99, 235)" stopOpacity="0.3" />
              <stop offset="100%" stopColor="rgb(37, 99, 235)" stopOpacity="0.05" />
            </linearGradient>
          </defs>
          <path d={areaPath} fill="url(#areaGradient)" />
          <path
            d={svgPath}
            fill="none"
            stroke="rgb(37, 99, 235)"
            strokeWidth="2"
            vectorEffect="non-scaling-stroke"
          />
        </svg>
      </div>

      {data.disclaimer && (
        <p className="mt-3 text-xs text-gray-500">{data.disclaimer}</p>
      )}
    </div>
  );
}