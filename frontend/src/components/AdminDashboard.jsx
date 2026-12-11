import React, { useEffect, useState } from "react";
import {
  ArrowDown,
  ArrowUp,
  Download,
  Home,
  LogOut,
  Minus,
  UserCheck,
  UserX,
} from "lucide-react";
import { barWidth, money, numberValue } from "../utils";

function BarChart({ rows, t }) {
  if (!rows || rows.length === 0) return <p className="empty-state">{t.noData}</p>;
  return (
    <div className="bar-chart">
      {rows.map((item) => (
        <div className="bar-row" key={item.name}>
          <span>{item.name}</span>
          <div><strong style={{ width: barWidth(item.count, rows) }} /></div>
          <b>{item.count}</b>
        </div>
      ))}
    </div>
  );
}

function Delta({ current, previous, t }) {
  const diff = current - previous;
  if (diff === 0) {
    return (
      <small className="delta delta-flat" title={t.vsPrevious}>
        <Minus size={13} /> 0
      </small>
    );
  }
  const isUp = diff > 0;
  return (
    <small className={isUp ? "delta delta-up" : "delta delta-down"} title={t.vsPrevious}>
      {isUp ? <ArrowUp size={13} /> : <ArrowDown size={13} />}
      {Math.abs(diff)}
    </small>
  );
}

function MetricCard({ label, value, comparison, t }) {
  return (
    <article>
      <span>{label}</span>
      <strong>{value}</strong>
      {comparison && <Delta current={comparison.current} previous={comparison.previous} t={t} />}
    </article>
  );
}

export default function AdminDashboard({ api, t, language, changeLanguage, onHome, onLogout }) {
  const [adminMetrics, setAdminMetrics] = useState(null);
  const [adminLoading, setAdminLoading] = useState(false);
  const [adminDays, setAdminDays] = useState(7);
  const [adminRangeForm, setAdminRangeForm] = useState({ from: "", to: "" });
  const [adminUsers, setAdminUsers] = useState({ results: [], count: 0 });
  const [adminUsersPage, setAdminUsersPage] = useState(1);
  const [adminUsersSearch, setAdminUsersSearch] = useState("");
  const [adminProducts, setAdminProducts] = useState({ results: [], count: 0 });
  const [adminProductsPage, setAdminProductsPage] = useState(1);
  const [adminProductsSearch, setAdminProductsSearch] = useState("");
  const [message, setMessage] = useState("");

  const accessDenied = message && message.toLowerCase().includes("permission");

  function adminMetricsQuery() {
    if (adminRangeForm.from && adminRangeForm.to) {
      return `from=${adminRangeForm.from}&to=${adminRangeForm.to}`;
    }
    return `days=${adminDays}`;
  }

  async function loadAdminMetrics() {
    setAdminLoading(true);
    setMessage("");
    try {
      const data = await api(`/admin/dashboard/metrics?${adminMetricsQuery()}`);
      setAdminMetrics(data);
    } catch (error) {
      setAdminMetrics(null);
      setMessage(error.message);
    } finally {
      setAdminLoading(false);
    }
  }

  async function loadAdminUsers(page = adminUsersPage, search = adminUsersSearch) {
    try {
      const params = new URLSearchParams({ page: String(page) });
      if (search) params.set("search", search);
      const data = await api(`/admin/users/?${params.toString()}`);
      setAdminUsers(data);
      setAdminUsersPage(page);
    } catch (error) {
      setMessage(error.message);
    }
  }

  async function loadAdminProducts(page = adminProductsPage, search = adminProductsSearch) {
    try {
      const params = new URLSearchParams({ page: String(page) });
      if (search) params.set("search", search);
      const data = await api(`/admin/products/?${params.toString()}`);
      setAdminProducts(data);
      setAdminProductsPage(page);
    } catch (error) {
      setMessage(error.message);
    }
  }

  useEffect(() => {
    loadAdminMetrics();
    loadAdminUsers(1, "");
    loadAdminProducts(1, "");
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);

  function applyDateRange(event) {
    event.preventDefault();
    loadAdminMetrics();
  }

  function selectDaysPreset(days) {
    setAdminDays(days);
    setAdminRangeForm({ from: "", to: "" });
    setAdminLoading(true);
    setMessage("");
    api(`/admin/dashboard/metrics?days=${days}`)
      .then((data) => setAdminMetrics(data))
      .catch((error) => {
        setAdminMetrics(null);
        setMessage(error.message);
      })
      .finally(() => setAdminLoading(false));
  }

  async function toggleUserActive(targetUser) {
    const action = targetUser.is_active ? "deactivate" : "activate";
    try {
      await api(`/admin/users/${targetUser.id}/${action}/`, { method: "POST" });
      await loadAdminUsers(adminUsersPage, adminUsersSearch);
    } catch (error) {
      setMessage(error.message);
    }
  }

  function exportMetricsCsv() {
    if (!adminMetrics) return;
    const rows = [["section", "metric", "value"]];
    Object.entries(adminMetrics).forEach(([section, values]) => {
      if (section === "period" || section === "ai_usage_over_time") return;
      if (section === "period_comparison") {
        Object.entries(values).forEach(([metric, comparison]) => {
          rows.push([section, `${metric}_current`, comparison.current]);
          rows.push([section, `${metric}_previous`, comparison.previous]);
        });
        return;
      }
      if (values && typeof values === "object" && !Array.isArray(values)) {
        Object.entries(values).forEach(([metric, value]) => {
          if (value && typeof value === "object") return;
          rows.push([section, metric, value]);
        });
      }
    });

    const csv = rows.map((row) => row.map((cell) => `"${String(cell).replaceAll('"', '""')}"`).join(",")).join("\n");
    const blob = new Blob([csv], { type: "text/csv;charset=utf-8;" });
    const url = URL.createObjectURL(blob);
    const link = document.createElement("a");
    link.href = url;
    link.download = `admin-metrics-${new Date().toISOString().slice(0, 10)}.csv`;
    document.body.appendChild(link);
    link.click();
    document.body.removeChild(link);
    URL.revokeObjectURL(url);
  }

  return (
    <main className="app-shell">
      <header>
        <div>
          <h1>{t.adminDashboard}</h1>
          <p>{t.subtitle}</p>
        </div>
        <div className="header-actions">
          <div className="language-switch">
            <button className={language === "en" ? "active" : ""} onClick={() => changeLanguage("en")}>EN</button>
            <button className={language === "ru" ? "active" : ""} onClick={() => changeLanguage("ru")}>RU</button>
          </div>
          <button className="icon-button" onClick={onHome}>
            <Home size={18} />
            {t.home}
          </button>
          <button className="icon-button" onClick={onLogout}>
            <LogOut size={18} />
            {t.logout}
          </button>
        </div>
      </header>

      <section className="panel admin-controls">
        <div className="date-range-presets">
          <button className={adminDays === 7 && !adminRangeForm.from ? "active" : ""} onClick={() => selectDaysPreset(7)}>
            {t.last7Days}
          </button>
          <button className={adminDays === 30 && !adminRangeForm.from ? "active" : ""} onClick={() => selectDaysPreset(30)}>
            {t.last30Days}
          </button>
          <button className={adminDays === 90 && !adminRangeForm.from ? "active" : ""} onClick={() => selectDaysPreset(90)}>
            {t.last90Days}
          </button>
        </div>
        <form className="date-range-form" onSubmit={applyDateRange}>
          <input
            type="date"
            value={adminRangeForm.from}
            onChange={(event) => setAdminRangeForm({ ...adminRangeForm, from: event.target.value })}
            aria-label={t.fromLabel}
          />
          <input
            type="date"
            value={adminRangeForm.to}
            onChange={(event) => setAdminRangeForm({ ...adminRangeForm, to: event.target.value })}
            aria-label={t.toLabel}
          />
          <button type="submit">{t.apply}</button>
        </form>
        <button className="icon-button" onClick={exportMetricsCsv} disabled={!adminMetrics}>
          <Download size={17} />
          {t.exportCsv}
        </button>
      </section>

      {adminLoading && <p className="message">{t.generating}</p>}
      {accessDenied && <section className="panel"><h2>{t.accessDenied}</h2></section>}
      {!adminLoading && !accessDenied && !adminMetrics && <section className="panel"><p>{message || t.noData}</p></section>}

      {adminMetrics && (
        <>
          <section className="stats admin-stats">
            <MetricCard t={t} label={t.totalUsers} value={numberValue(adminMetrics.users?.total_users)} />
            <MetricCard t={t} label={t.totalProducts} value={numberValue(adminMetrics.inventory?.total_products)} />
            <MetricCard t={t} label={t.expiringSoon} value={numberValue(adminMetrics.inventory?.expiring_soon)} />
            <MetricCard t={t} label={t.expiredProducts || "Expired Products"} value={numberValue(adminMetrics.inventory?.expired_products)} />
            <MetricCard t={t} label={t.totalAiRequests} value={numberValue(adminMetrics.ai_usage?.total_ai_requests)} />
            <MetricCard t={t} label={t.totalTokens} value={numberValue(adminMetrics.ai_usage?.total_tokens)} />
            <MetricCard t={t} label={t.estimatedCost} value={money(adminMetrics.ai_usage?.estimated_cost)} />
          </section>

          <section className="panel">
            <h2>{t.dateRange} ({adminMetrics.period?.start} - {adminMetrics.period?.end})</h2>
            <section className="stats admin-stats">
              <MetricCard
                t={t}
                label={t.activeUsersPeriod}
                value={numberValue(adminMetrics.period_comparison?.active_users?.current)}
                comparison={adminMetrics.period_comparison?.active_users}
              />
              <MetricCard
                t={t}
                label={t.newUsersPeriod}
                value={numberValue(adminMetrics.period_comparison?.new_users?.current)}
                comparison={adminMetrics.period_comparison?.new_users}
              />
              <MetricCard
                t={t}
                label={t.productsAddedPeriod}
                value={numberValue(adminMetrics.period_comparison?.products_added?.current)}
                comparison={adminMetrics.period_comparison?.products_added}
              />
              <MetricCard
                t={t}
                label={t.recipesGeneratedPeriod}
                value={numberValue(adminMetrics.period_comparison?.recommendations?.current)}
                comparison={adminMetrics.period_comparison?.recommendations}
              />
              <MetricCard
                t={t}
                label={t.aiRequestsPeriod}
                value={numberValue(adminMetrics.period_comparison?.ai_requests?.current)}
                comparison={adminMetrics.period_comparison?.ai_requests}
              />
              <MetricCard
                t={t}
                label={t.aiTokensPeriod}
                value={numberValue(adminMetrics.period_comparison?.ai_tokens?.current)}
                comparison={adminMetrics.period_comparison?.ai_tokens}
              />
              <MetricCard
                t={t}
                label={t.alertsPeriod}
                value={numberValue(adminMetrics.period_comparison?.expiration_alerts?.current)}
                comparison={adminMetrics.period_comparison?.expiration_alerts}
              />
            </section>
          </section>

          <section className="layout">
            <div className="panel">
              <h2>{t.mostAddedProducts}</h2>
              <BarChart t={t} rows={adminMetrics.inventory?.most_added_products || []} />
            </div>
            <div className="panel">
              <h2>{t.mostRecommendedRecipes}</h2>
              <BarChart t={t} rows={adminMetrics.recommendations?.most_recommended_recipes || []} />
            </div>
          </section>

          <section className="layout">
            <div className="panel">
              <h2>{t.aiTokenUsage}</h2>
              <BarChart
                t={t}
                rows={(adminMetrics.ai_usage_over_time || []).map((item) => ({
                  name: item.day,
                  count: item.total_tokens,
                }))}
              />
            </div>
            <div className="panel admin-table">
              <h2>{t.aiUsageSummary}</h2>
              <dl>
                <dt>{t.inputTokens}</dt><dd>{numberValue(adminMetrics.ai_usage?.input_tokens)}</dd>
                <dt>{t.outputTokens}</dt><dd>{numberValue(adminMetrics.ai_usage?.output_tokens)}</dd>
                <dt>{t.totalTokens}</dt><dd>{numberValue(adminMetrics.ai_usage?.total_tokens)}</dd>
                <dt>{t.averageTokens}</dt><dd>{numberValue(adminMetrics.ai_usage?.average_tokens_per_request)}</dd>
                <dt>{t.estimatedCost}</dt><dd>{money(adminMetrics.ai_usage?.estimated_cost)}</dd>
              </dl>
            </div>
          </section>

          <section className="layout">
            <div className="panel admin-table">
              <h2>{t.foodWasteRate}</h2>
              <dl>
                <dt>{t.foodWasteRate}</dt><dd>{numberValue(adminMetrics.food_waste?.expired_products_rate)}%</dd>
                <dt>{t.productsSaved}</dt><dd>{numberValue(adminMetrics.food_waste?.products_saved_from_expiration)}</dd>
                <dt>{t.averageProducts}</dt><dd>{numberValue(adminMetrics.inventory?.average_products_per_user)}</dd>
              </dl>
            </div>
            <div className="panel admin-table">
              <h2>{t.successRate}</h2>
              <dl>
                <dt>{t.successRate}</dt><dd>{numberValue(adminMetrics.recommendations?.recommendation_success_rate)}%</dd>
                <dt>{t.alertsShown}</dt><dd>{numberValue(adminMetrics.notifications?.expiration_alerts_shown)}</dd>
                <dt>{t.productsUsedAfterAlert}</dt><dd>{numberValue(adminMetrics.notifications?.products_used_after_alert)}</dd>
                <dt>{t.alertEffectiveness}</dt><dd>{numberValue(adminMetrics.notifications?.alert_effectiveness_rate)}%</dd>
              </dl>
            </div>
          </section>
        </>
      )}

      <section className="panel">
        <div className="section-title">
          <h2>{t.usersTable}</h2>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              loadAdminUsers(1, adminUsersSearch);
            }}
          >
            <input
              placeholder={t.searchPlaceholder}
              value={adminUsersSearch}
              onChange={(event) => setAdminUsersSearch(event.target.value)}
            />
          </form>
        </div>
        <div className="admin-data-table">
          <table>
            <thead>
              <tr>
                <th>{t.username}</th>
                <th>{t.email}</th>
                <th>{t.joined}</th>
                <th>{t.statusColumn}</th>
                <th>{t.actions}</th>
              </tr>
            </thead>
            <tbody>
              {(adminUsers.results || []).map((item) => (
                <tr key={item.id}>
                  <td>{item.username}</td>
                  <td>{item.email}</td>
                  <td>{(item.date_joined || "").slice(0, 10)}</td>
                  <td>{item.is_active ? t.activeStatus : t.inactiveStatus}</td>
                  <td>
                    <button className="icon-button" onClick={() => toggleUserActive(item)}>
                      {item.is_active ? <UserX size={15} /> : <UserCheck size={15} />}
                      {item.is_active ? t.deactivate : t.activate}
                    </button>
                  </td>
                </tr>
              ))}
              {(adminUsers.results || []).length === 0 && (
                <tr><td colSpan="5" className="empty-state">{t.noResults}</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="pagination">
          <button disabled={!adminUsers.previous} onClick={() => loadAdminUsers(adminUsersPage - 1, adminUsersSearch)}>
            {t.previousPage}
          </button>
          <span>{t.pageLabel} {adminUsersPage}</span>
          <button disabled={!adminUsers.next} onClick={() => loadAdminUsers(adminUsersPage + 1, adminUsersSearch)}>
            {t.nextPage}
          </button>
        </div>
      </section>

      <section className="panel">
        <div className="section-title">
          <h2>{t.productsTable}</h2>
          <form
            onSubmit={(event) => {
              event.preventDefault();
              loadAdminProducts(1, adminProductsSearch);
            }}
          >
            <input
              placeholder={t.searchPlaceholder}
              value={adminProductsSearch}
              onChange={(event) => setAdminProductsSearch(event.target.value)}
            />
          </form>
        </div>
        <div className="admin-data-table">
          <table>
            <thead>
              <tr>
                <th>{t.productName}</th>
                <th>{t.ownerColumn}</th>
                <th>{t.quantity}</th>
                <th>{t.expiresOn}</th>
                <th>{t.statusColumn}</th>
              </tr>
            </thead>
            <tbody>
              {(adminProducts.results || []).map((item) => (
                <tr key={item.id}>
                  <td>{item.name}</td>
                  <td>{item.owner}</td>
                  <td>{item.quantity ?? "-"} {item.unit !== "none" ? item.unit : ""}</td>
                  <td>{item.expiration_date || "-"}</td>
                  <td>{item.status}</td>
                </tr>
              ))}
              {(adminProducts.results || []).length === 0 && (
                <tr><td colSpan="5" className="empty-state">{t.noResults}</td></tr>
              )}
            </tbody>
          </table>
        </div>
        <div className="pagination">
          <button disabled={!adminProducts.previous} onClick={() => loadAdminProducts(adminProductsPage - 1, adminProductsSearch)}>
            {t.previousPage}
          </button>
          <span>{t.pageLabel} {adminProductsPage}</span>
          <button disabled={!adminProducts.next} onClick={() => loadAdminProducts(adminProductsPage + 1, adminProductsSearch)}>
            {t.nextPage}
          </button>
        </div>
      </section>
    </main>
  );
}
