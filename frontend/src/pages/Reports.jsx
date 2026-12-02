import React from 'react';
import { BarChart3, Download, FileSpreadsheet, Printer } from 'lucide-react';
import api from '../services/api';
import { Card, Button } from '../components/common/UIComponents';

export const Reports = () => {
  const downloadCsv = async (type) => {
    try {
      const res = await api.get(`/reports/export-csv?type=${type}`, { responseType: 'blob' });
      const url = window.URL.createObjectURL(new Blob([res.data]));
      const link = document.createElement('a');
      link.href = url;
      link.setAttribute('download', `stocksense_${type}_report.csv`);
      document.body.appendChild(link);
      link.click();
      link.remove();
    } catch (err) {
      alert('Failed to export CSV report.');
    }
  };

  return (
    <div className="space-y-6 font-sans">
      <div className="pb-1 border-b border-slate-200/60 dark:border-white/[0.06]">
        <h1 className="text-xl font-bold text-slate-900 dark:text-white tracking-tight">
          Executive Reports & Ledger Exports
        </h1>
        <p className="text-xs text-slate-500 dark:text-slate-400 mt-1">
          Generate audit-ready reports formatted for accounting, inventory valuation, and supplier reconciliations.
        </p>
      </div>

      <div className="grid grid-cols-1 md:grid-cols-3 gap-5">
        <Card
          title="Inventory Valuation Report"
          subtitle="Snapshot of on-hand assets, purchase costs, and stock levels"
        >
          <div className="space-y-4 pt-1">
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Includes product SKU, category mapping, unit costs, on-hand balances, and cumulative asset value.
            </p>
            <Button
              onClick={() => downloadCsv('inventory')}
              className="w-full text-xs font-medium"
              variant="secondary"
              icon={Download}
            >
              Export Inventory CSV
            </Button>
          </div>
        </Card>

        <Card
          title="Sales & Profitability Report"
          subtitle="Detailed transactional breakdown with tax, subtotal, and gross margins"
        >
          <div className="space-y-4 pt-1">
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Export every POS sale invoice, cashier timestamp, payment method, tax amount, and calculated gross margin.
            </p>
            <Button
              onClick={() => downloadCsv('sales')}
              className="w-full text-xs font-medium"
              variant="secondary"
              icon={Download}
            >
              Export Sales CSV
            </Button>
          </div>
        </Card>

        <Card
          title="Batch & Expiry Audit Report"
          subtitle="FEFO audit schedule with remaining shelf life and quarantine states"
        >
          <div className="space-y-4 pt-1">
            <p className="text-xs text-slate-500 dark:text-slate-400">
              Detailed tracking of every batch, manufacturing date, expiry date countdown, and supplier purchase price.
            </p>
            <Button
              onClick={() => downloadCsv('batches')}
              className="w-full text-xs font-medium"
              variant="secondary"
              icon={Download}
            >
              Export Batches CSV
            </Button>
          </div>
        </Card>
      </div>
    </div>
  );
};
