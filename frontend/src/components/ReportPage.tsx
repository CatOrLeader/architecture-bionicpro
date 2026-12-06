import React, { useState } from 'react';
import { useKeycloak } from '@react-keycloak/web';

const ReportPage: React.FC = () => {
  const { keycloak, initialized } = useKeycloak();
  const [start, setStart] = useState('');
  const [end, setEnd] = useState('');
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');

  const downloadReport = async (event: React.FormEvent) => {
    event.preventDefault();
    setLoading(true);
    setError('');
    try {
      await keycloak.updateToken(30);
      if (!keycloak.token) throw new Error('Войдите в систему.');
      const url = new URL('/reports', process.env.REACT_APP_API_URL);
      if (start && end) {
        url.searchParams.set('start', start);
        url.searchParams.set('end', end);
      }
      const response = await fetch(url.toString(), {
        headers: { Authorization: `Bearer ${keycloak.token}` }
      });
      if (!response.ok) {
        const body = await response.json().catch(() => ({}));
        throw new Error(typeof body.detail === 'string' ? body.detail : 'Не удалось получить отчёт.');
      }
      const link = document.createElement('a');
      const file = URL.createObjectURL(await response.blob());
      link.href = file;
      link.download = start ? `report-${start}-${end}.csv` : 'report.csv';
      document.body.appendChild(link);
      link.click();
      link.remove();
      window.setTimeout(() => URL.revokeObjectURL(file), 1000);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Не удалось получить отчёт. Войдите ещё раз.');
    } finally {
      setLoading(false);
    }
  };

  if (!initialized) return <div>Загрузка…</div>;

  if (!keycloak.authenticated) {
    return (
      <div className="flex flex-col items-center justify-center min-h-screen bg-gray-100">
        <button onClick={() => keycloak.login()} className="px-4 py-2 bg-blue-500 text-white rounded">
          Войти
        </button>
      </div>
    );
  }

  return (
    <main className="flex flex-col items-center justify-center min-h-screen bg-gray-100">
      <form onSubmit={downloadReport} className="p-8 bg-white rounded-lg shadow-md space-y-4">
        <h1 className="text-2xl font-bold">Отчёт о работе протезов</h1>
        <p>Оставьте даты пустыми, чтобы скачать отчёт за последний обработанный день.</p>
        <label className="block">
          С <input type="date" value={start} max={end || undefined} required={Boolean(end)}
            onChange={event => setStart(event.target.value)} />
        </label>
        <label className="block">
          По <input type="date" value={end} min={start || undefined} required={Boolean(start)}
            onChange={event => setEnd(event.target.value)} />
        </label>
        <button type="submit" disabled={loading}
          className="px-4 py-2 bg-blue-500 text-white rounded hover:bg-blue-600 disabled:opacity-50">
          {loading ? 'Загрузка…' : 'Скачать CSV'}
        </button>
        {error && <p role="alert" className="text-red-700">{error}</p>}
      </form>
    </main>
  );
};

export default ReportPage;
