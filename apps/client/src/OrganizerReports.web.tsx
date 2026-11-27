import React, { useEffect, useState } from 'react';
import { BarChart3, Download } from 'lucide-react';
import { api, downloadFile, hours } from './api';
import './service.css';

type OrganizerReport = {
  totals: {
    registered: number;
    confirmed: number;
    attended: number;
    verified_minutes: number;
    goods_received: number;
    kits_completed: number;
    avg_fill_rate_pct: number;
  };
  by_event: {
    project_id: string;
    title: string;
    starts_at: string | null;
    service_date_local: string;
    registered: number;
    confirmed: number;
    attended: number;
    slots_total: number;
    fill_rate_pct: number;
    verified_minutes: number;
    goods_received: number;
    kits_completed: number;
  }[];
  by_volunteer: {
    user_id: string;
    name: string;
    events_attended: number;
    verified_minutes: number;
  }[];
  by_month: {
    month: string;
    verified_minutes: number;
    events_count: number;
  }[];
};

export default function OrganizerReports({
  version,
  onOpen,
}: {
  version: number;
  onOpen: (projectId: string) => void;
}) {
  const [fromDate, setFromDate] = useState('');
  const [toDate, setToDate] = useState('');
  const [report, setReport] = useState<OrganizerReport | null>(null);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    const controller = new AbortController();
    const qs = new URLSearchParams();
    if (fromDate) qs.set('from_date', fromDate);
    if (toDate) qs.set('to_date', toDate);
    const suffix = qs.toString() ? `?${qs.toString()}` : '';
    api<OrganizerReport>(`/organizer/reports${suffix}`, undefined, controller.signal)
      .then((res) => {
        if (!controller.signal.aborted) {
          setReport(res);
          setError('');
        }
      })
      .catch((e) => {
        if (!controller.signal.aborted) setError((e as Error).message);
      });
    return () => controller.abort();
  }, [version, fromDate, toDate]);

  async function exportCsv() {
    setBusy(true);
    setError('');
    try {
      const qs = new URLSearchParams();
      if (fromDate) qs.set('from_date', fromDate);
      if (toDate) qs.set('to_date', toDate);
      const suffix = qs.toString() ? `?${qs.toString()}` : '';
      await downloadFile(`/organizer/reports.csv${suffix}`, 'localhands-organizer-report.csv');
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="lh-org-reports">
      <div className="lh-service-filters">
        <label className="rg-field">
          From
          <input type="date" value={fromDate} onChange={(e) => setFromDate(e.target.value)} />
        </label>
        <label className="rg-field">
          To
          <input type="date" value={toDate} onChange={(e) => setToDate(e.target.value)} />
        </label>
        <div className="lh-org-report-export">
          <button
            type="button"
            className="rg-button"
            disabled={busy || !report}
            onClick={() => void exportCsv()}>
            <Download size={15} />
            Download org CSV
          </button>
        </div>
      </div>

      {error && (
        <div className="rg-error" role="alert">
          {error}
        </div>
      )}

      {!report ? (
        <p role="status">Building your report…</p>
      ) : (
        <>
          <div className="lh-organizer-stats lh-org-report-totals">
            <div className="lh-organizer-stat">
              <strong>{report.totals.registered}</strong>
              <span>Registered</span>
            </div>
            <div className="lh-organizer-stat">
              <strong>{report.totals.attended}</strong>
              <span>Attended</span>
            </div>
            <div className="lh-organizer-stat">
              <strong>{hours(report.totals.verified_minutes)}</strong>
              <span>Verified hours</span>
            </div>
            <div className="lh-organizer-stat">
              <strong>{report.totals.goods_received}</strong>
              <span>Goods received</span>
            </div>
            <div className="lh-organizer-stat">
              <strong>{report.totals.kits_completed}</strong>
              <span>Kits completed</span>
            </div>
            <div className="lh-organizer-stat">
              <strong>{report.totals.avg_fill_rate_pct}%</strong>
              <span>Avg fill rate</span>
            </div>
          </div>

          {report.by_event.length > 0 ? (
            <div className="lh-table-scroll">
              <table className="lh-service-table">
                <thead>
                  <tr>
                    <th>Effort</th>
                    <th>Local date</th>
                    <th>Staffing fill</th>
                    <th>Verified hours</th>
                    <th>Goods / kits</th>
                  </tr>
                </thead>
                <tbody>
                  {report.by_event.map((ev) => (
                    <tr key={ev.project_id}>
                      <td>
                        <button type="button" className="rg-text-button" onClick={() => onOpen(ev.project_id)}>
                          {ev.title}
                        </button>
                      </td>
                      <td>{ev.service_date_local}</td>
                      <td>
                        <span>
                          {ev.confirmed}/{ev.slots_total} confirmed · {ev.fill_rate_pct}%
                        </span>
                        <div className="rg-progress">
                          <i style={{ width: `${ev.fill_rate_pct}%` }} />
                        </div>
                      </td>
                      <td>{hours(ev.verified_minutes)}</td>
                      <td>
                        {ev.goods_received} items · {ev.kits_completed} kits
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <p className="rg-hint">No hosted events or goals match the chosen date window.</p>
          )}

          {report.by_volunteer.length > 0 && (
            <div className="lh-org-volunteer-totals">
              <h3>
                <BarChart3 size={16} style={{ verticalAlign: 'middle', marginRight: 6 }} />
                Top verified volunteers across your hosted efforts
              </h3>
              <div className="lh-table-scroll">
                <table className="lh-service-table">
                  <thead>
                    <tr>
                      <th>Volunteer</th>
                      <th>Efforts verified</th>
                      <th>Total verified time</th>
                    </tr>
                  </thead>
                  <tbody>
                    {report.by_volunteer.slice(0, 10).map((vol) => (
                      <tr key={vol.user_id}>
                        <td>
                          <strong>{vol.name}</strong>
                        </td>
                        <td>{vol.events_attended}</td>
                        <td>{hours(vol.verified_minutes)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </>
      )}
    </div>
  );
}
