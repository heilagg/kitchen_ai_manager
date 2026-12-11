import React from "react";
import { PackagePlus, Trash2 } from "lucide-react";
import { unitValues } from "../i18n";
import { amountText } from "../utils";
import QuickAdd from "./QuickAdd";

export default function ProductTable({ t, products, productForm, setProductForm, onSubmit, onDelete, api, language, onAdded, setMessage }) {
  return (
    <div className="panel">
      <h2>{t.inventory}</h2>
      {api && <QuickAdd t={t} api={api} language={language} onAdded={onAdded} setMessage={setMessage} />}
      <form className="product-form" onSubmit={onSubmit}>
        <input
          placeholder={t.productName}
          value={productForm.name}
          onChange={(event) => setProductForm({ ...productForm, name: event.target.value })}
          required
        />
        <input
          placeholder={t.quantity}
          type="number"
          min="0"
          step="0.01"
          value={productForm.quantity}
          onChange={(event) => setProductForm({ ...productForm, quantity: event.target.value })}
        />
        <select
          value={productForm.unit}
          onChange={(event) => setProductForm({ ...productForm, unit: event.target.value })}
        >
          {unitValues.map((unit) => (
            <option value={unit} key={unit}>{t.unitOptions[unit]}</option>
          ))}
        </select>
        <input
          type="date"
          value={productForm.expiration_date}
          onChange={(event) => setProductForm({ ...productForm, expiration_date: event.target.value })}
        />
        <button type="submit">
          <PackagePlus size={17} />
          {productForm.id ? t.update : t.add}
        </button>
      </form>

      <div className="table">
        {products.map((product) => (
          <div className={product.expires_soon ? "row urgent" : "row"} key={product.id}>
            <div>
              <strong>{product.name}</strong>
              <span>{amountText(product, t)}</span>
            </div>
            <span>
              {product.expiration_date || t.aiWillEstimate}
              {product.expiration_date_is_estimated && <em className="estimated">{t.aiEstimate}</em>}
            </span>
            <span>{product.days_until_expiration === null ? t.unknown : `${product.days_until_expiration} ${t.days}`}</span>
            <button
              title="Edit"
              onClick={() =>
                setProductForm({
                  id: product.id,
                  name: product.name,
                  quantity: product.quantity ?? "",
                  unit: product.unit || "none",
                  expiration_date: product.expiration_date || "",
                })
              }
            >
              {t.edit}
            </button>
            <button title={t.delete} onClick={() => onDelete(product.id)}>
              <Trash2 size={16} />
            </button>
          </div>
        ))}
      </div>
    </div>
  );
}
