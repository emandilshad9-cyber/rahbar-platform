"use client";

import { useState, useEffect, type FormEvent } from "react";
import { ApiError } from "@/lib/api-client";
import { HoldingCreateRequestSchema } from "@/lib/schemas/api";
import type {
  AssetClass,
  EntryUnit,
  HoldingCreateRequest,
  HoldingCreateResponse,
} from "@/types/api";

interface AddHoldingModalProps {
  isOpen: boolean;
  onClose: () => void;
  onSubmitHolding: (payload: HoldingCreateRequest) => Promise<HoldingCreateResponse>;
}

const GOLD_UNITS: { value: EntryUnit; label: string }[] = [
  { value: "TOLA", label: "Tola" },
  { value: "TEN_GRAM", label: "10 Grams" },
  { value: "GRAM", label: "Gram" },
];

const NON_GOLD_UNITS: { value: EntryUnit; label: string }[] = [
  { value: "UNIT", label: "Unit" },
];

export function AddHoldingModal({
  isOpen,
  onClose,
  onSubmitHolding,
}: AddHoldingModalProps) {
  const [assetClass, setAssetClass] = useState<AssetClass>("GOLD");
  const [quantity, setQuantity] = useState("");
  const [unit, setUnit] = useState<EntryUnit>("TOLA");
  const [buyPricePkr, setBuyPricePkr] = useState("");
  const [purchaseDate, setPurchaseDate] = useState("");
  const [fieldErrors, setFieldErrors] = useState<Record<string, string>>({});
  const [generalError, setGeneralError] = useState<string | null>(null);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const availableUnits = assetClass === "GOLD" ? GOLD_UNITS : NON_GOLD_UNITS;

  useEffect(() => {
    if (assetClass === "GOLD" && unit === "UNIT") {
      setUnit("TOLA");
    } else if (assetClass !== "GOLD" && !["UNIT"].includes(unit)) {
      setUnit("UNIT");
    }
  }, [assetClass, unit]);

  if (!isOpen) {
    return null;
  }

  const resetForm = () => {
    setAssetClass("GOLD");
    setQuantity("");
    setUnit("TOLA");
    setBuyPricePkr("");
    setPurchaseDate("");
    setFieldErrors({});
    setGeneralError(null);
  };

  const handleClose = () => {
    if (!isSubmitting) {
      resetForm();
      onClose();
    }
  };

  const handleSubmit = async (e: FormEvent<HTMLFormElement>) => {
    e.preventDefault();
    setFieldErrors({});
    setGeneralError(null);

    const parsed = HoldingCreateRequestSchema.safeParse({
      asset_class: assetClass,
      quantity,
      unit,
      buy_price_pkr: buyPricePkr,
      purchase_date: purchaseDate,
    });

    if (!parsed.success) {
      const nextErrors: Record<string, string> = {};
      for (const issue of parsed.error.issues) {
        const key = String(issue.path[0] ?? "form");
        if (!nextErrors[key]) {
          nextErrors[key] = issue.message;
        }
      }
      setFieldErrors(nextErrors);
      return;
    }

    setIsSubmitting(true);
    try {
      await onSubmitHolding(parsed.data);
      resetForm();
      onClose();
    } catch (err) {
      if (err instanceof ApiError) {
        if (err.body.error.details.length > 0) {
          const apiFieldErrors: Record<string, string> = {};
          for (const detail of err.body.error.details) {
            const cleanField = detail.field.replace(/^body\./, "");
            apiFieldErrors[cleanField] = detail.issue;
          }
          setFieldErrors(apiFieldErrors);
        }
        setGeneralError(err.message);
      } else {
        setGeneralError(err instanceof Error ? err.message : "Failed to save holding.");
      }
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="add-holding-title"
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
    >
      <div className="w-full max-w-md rounded-xl bg-white p-6 shadow-xl">
        <div className="flex items-center justify-between border-b pb-3">
          <h2 id="add-holding-title" className="text-lg font-semibold text-gray-900">
            Add Asset Holding
          </h2>
          <button
            type="button"
            onClick={handleClose}
            disabled={isSubmitting}
            className="rounded px-2 py-1 text-sm text-gray-500 hover:bg-gray-100"
          >
            Close
          </button>
        </div>

        <form onSubmit={handleSubmit} className="mt-4 space-y-4" noValidate>
          {generalError && (
            <div
              role="alert"
              className="rounded-md border border-red-200 bg-red-50 px-3 py-2 text-xs text-red-700"
            >
              {generalError}
            </div>
          )}

          <div>
            <label htmlFor="holding-asset-class" className="block text-xs font-medium text-gray-700">
              Asset Class
            </label>
            <select
              id="holding-asset-class"
              value={assetClass}
              onChange={(e) => setAssetClass(e.target.value as AssetClass)}
              className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
            >
              <option value="GOLD">Gold</option>
              <option value="STOCK">Shariah Stock / ETF</option>
              <option value="PROPERTY">Property</option>
              <option value="BUSINESS">Business</option>
            </select>
            {fieldErrors.asset_class && (
              <p className="mt-1 text-xs text-red-600">{fieldErrors.asset_class}</p>
            )}
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="holding-quantity" className="block text-xs font-medium text-gray-700">
                Quantity
              </label>
              <input
                id="holding-quantity"
                type="text"
                inputMode="decimal"
                placeholder="e.g. 2.5"
                value={quantity}
                onChange={(e) => setQuantity(e.target.value)}
                className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
              />
              {fieldErrors.quantity && (
                <p className="mt-1 text-xs text-red-600">{fieldErrors.quantity}</p>
              )}
            </div>

            <div>
              <label htmlFor="holding-unit" className="block text-xs font-medium text-gray-700">
                Unit
              </label>
              <select
                id="holding-unit"
                value={unit}
                onChange={(e) => setUnit(e.target.value as EntryUnit)}
                className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
              >
                {availableUnits.map((u) => (
                  <option key={u.value} value={u.value}>
                    {u.label}
                  </option>
                ))}
              </select>
              {fieldErrors.unit && (
                <p className="mt-1 text-xs text-red-600">{fieldErrors.unit}</p>
              )}
            </div>
          </div>

          <div>
            <label htmlFor="holding-buy-price" className="block text-xs font-medium text-gray-700">
              Buy Price (PKR per unit)
            </label>
            <input
              id="holding-buy-price"
              type="text"
              inputMode="decimal"
              placeholder="e.g. 275000"
              value={buyPricePkr}
              onChange={(e) => setBuyPricePkr(e.target.value)}
              className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
            />
            {fieldErrors.buy_price_pkr && (
              <p className="mt-1 text-xs text-red-600">{fieldErrors.buy_price_pkr}</p>
            )}
          </div>

          <div>
            <label htmlFor="holding-purchase-date" className="block text-xs font-medium text-gray-700">
              Purchase Date
            </label>
            <input
              id="holding-purchase-date"
              type="date"
              value={purchaseDate}
              onChange={(e) => setPurchaseDate(e.target.value)}
              className="mt-1 w-full rounded-md border border-gray-300 px-3 py-2 text-sm text-gray-900"
            />
            {fieldErrors.purchase_date && (
              <p className="mt-1 text-xs text-red-600">{fieldErrors.purchase_date}</p>
            )}
          </div>

          <div className="flex justify-end gap-2 border-t pt-4">
            <button
              type="button"
              onClick={handleClose}
              disabled={isSubmitting}
              className="rounded-md border border-gray-300 px-4 py-2 text-sm font-medium text-gray-700 hover:bg-gray-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={isSubmitting}
              className="rounded-md bg-emerald-700 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-800 disabled:opacity-50"
            >
              {isSubmitting ? "Saving..." : "Save Holding"}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}