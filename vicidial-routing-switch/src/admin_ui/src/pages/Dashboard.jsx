import React from 'react'
import { useQuery } from 'react-query'
import {
  ChartBarIcon,
  PhoneIcon,
  ServerIcon,
  ExclamationTriangleIcon,
  CheckCircleIcon,
  XCircleIcon,
  ClockIcon,
} from '@heroicons/react/24/outline'
import {
  LineChart,
  Line,
  BarChart,
  Bar,
  PieChart,
  Pie,
  Cell,
  XAxis,
  YAxis,
  CartesianGrid,
  Tooltip,
  Legend,
  ResponsiveContainer,
} from 'recharts'
import api from '../services/api'

const Dashboard = () => {
  const { data: stats, isLoading } = useQuery(
    'dashboardStats',
    () => api.get('/metrics/dashboard'),
    { refetchInterval: 5000 }
  )

  if (isLoading) {
    return (
      <div className="flex items-center justify-center h-96">
        <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-primary-600"></div>
      </div>
    )
  }

  const systemHealthColor = {
    healthy: 'text-success-600 bg-success-100',
    degraded: 'text-warning-600 bg-warning-100',
    critical: 'text-danger-600 bg-danger-100',
  }

  const pieData = [
    { name: 'Answered', value: stats?.answered_calls_today || 0, color: '#22c55e' },
    { name: 'Failed', value: stats?.failed_calls_today || 0, color: '#ef4444' },
    { name: 'Other', value: (stats?.total_calls_today || 0) - (stats?.answered_calls_today || 0) - (stats?.failed_calls_today || 0), color: '#94a3b8' },
  ]

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex justify-between items-center">
        <h1 className="text-2xl font-bold text-gray-900">Dashboard</h1>
        <div className="flex items-center space-x-2">
          <span className="text-sm text-gray-500">System Status:</span>
          <span className={`px-3 py-1 rounded-full text-sm font-medium ${systemHealthColor[stats?.system_health || 'healthy']}`}>
            {stats?.system_health || 'Unknown'}
          </span>
        </div>
      </div>

      {/* Metric Cards */}
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-6">
        <div className="metric-card-info">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-gray-600">Total Carriers</p>
              <p className="text-2xl font-bold text-gray-900">{stats?.total_carriers || 0}</p>
              <p className="text-sm text-success-600">
                {stats?.active_carriers || 0} active
              </p>
            </div>
            <ServerIcon className="h-10 w-10 text-primary-500" />
          </div>
        </div>

        <div className="metric-card-success">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-gray-600">Calls Today</p>
              <p className="text-2xl font-bold text-gray-900">{stats?.total_calls_today || 0}</p>
              <p className="text-sm text-primary-600">
                {stats?.active_calls || 0} active
              </p>
            </div>
            <PhoneIcon className="h-10 w-10 text-success-500" />
          </div>
        </div>

        <div className="metric-card-warning">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-gray-600">Overall ASR</p>
              <p className="text-2xl font-bold text-gray-900">
                {((stats?.overall_asr || 0) * 100).toFixed(1)}%
              </p>
              <p className="text-sm text-gray-600">
                ACD: {(stats?.overall_acd || 0).toFixed(0)}s
              </p>
            </div>
            <ChartBarIcon className="h-10 w-10 text-warning-500" />
          </div>
        </div>

        <div className="metric-card-danger">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-sm text-gray-600">Active Alerts</p>
              <p className="text-2xl font-bold text-gray-900">{stats?.alerts_active || 0}</p>
              <p className="text-sm text-danger-600">
                {stats?.recent_issues?.length || 0} issues
              </p>
            </div>
            <ExclamationTriangleIcon className="h-10 w-10 text-danger-500" />
          </div>
        </div>
      </div>

      {/* Charts Row */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        {/* Top Carriers */}
        <div className="card">
          <div className="card-header">
            <h3 className="text-lg font-semibold">Top Performing Carriers</h3>
          </div>
          <div className="card-body">
            <ResponsiveContainer width="100%" height={300}>
              <BarChart data={stats?.top_carriers || []}>
                <CartesianGrid strokeDasharray="3 3" />
                <XAxis dataKey="name" />
                <YAxis />
                <Tooltip />
                <Bar dataKey="score" fill="#3b82f6" />
                <Bar dataKey="asr" fill="#22c55e" />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        {/* Call Distribution */}
        <div className="card">
          <div className="card-header">
            <h3 className="text-lg font-semibold">Call Distribution Today</h3>
          </div>
          <div className="card-body">
            <ResponsiveContainer width="100%" height={300}>
              <PieChart>
                <Pie
                  data={pieData}
                  cx="50%"
                  cy="50%"
                  labelLine={false}
                  label={(entry) => `${entry.name}: ${entry.value}`}
                  outerRadius={100}
                  fill="#8884d8"
                  dataKey="value"
                >
                  {pieData.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={entry.color} />
                  ))}
                </Pie>
                <Tooltip />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Recent Issues */}
      <div className="card">
        <div className="card-header">
          <h3 className="text-lg font-semibold">Recent Issues</h3>
        </div>
        <div className="card-body">
          {stats?.recent_issues?.length > 0 ? (
            <div className="overflow-x-auto">
              <table className="table">
                <thead className="table-header">
                  <tr>
                    <th className="table-cell font-medium text-gray-500">Type</th>
                    <th className="table-cell font-medium text-gray-500">Carrier</th>
                    <th className="table-cell font-medium text-gray-500">Status</th>
                    <th className="table-cell font-medium text-gray-500">Time</th>
                  </tr>
                </thead>
                <tbody className="table-body">
                  {stats.recent_issues.map((issue, index) => (
                    <tr key={index} className="table-row">
                      <td className="table-cell">
                        <span className="badge-warning">{issue.issue_type}</span>
                      </td>
                      <td className="table-cell font-medium">{issue.carrier_name}</td>
                      <td className="table-cell">
                        <span className={`badge ${issue.status === 'open' ? 'badge-danger' : 'badge-warning'}`}>
                          {issue.status}
                        </span>
                      </td>
                      <td className="table-cell text-gray-500">
                        <div className="flex items-center">
                          <ClockIcon className="h-4 w-4 mr-1" />
                          {new Date(issue.timestamp).toLocaleString()}
                        </div>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          ) : (
            <div className="text-center py-8 text-gray-500">
              <CheckCircleIcon className="h-12 w-12 mx-auto mb-2 text-success-500" />
              <p>No recent issues detected</p>
            </div>
          )}
        </div>
      </div>
    </div>
  )
}

export default Dashboard