import { useMemo, useState } from 'react'
import type { ReactNode } from 'react'
import {
  ArrowDownRight,
  ArrowUpRight,
  BarChart3,
  Clock3,
  Database,
  ExternalLink,
  Mail,
  ShieldAlert,
  Target,
  TrendingUp,
} from 'lucide-react'
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import analysisJson from './data/dashboard-analysis.json'
import './App.css'

type TrendDirection = 'up' | 'down' | 'flat'
type RiskLevel = 'High' | 'Medium' | 'Watch'

type RepresentativeEmail = {
  id: string
  subject: string
  body: string
  receivedDisplay: string
  channel: string
}

type TopicSummary = {
  id: string
  rank: number
  label: string
  keywords: string[]
  keywordCounts: Array<{ keyword: string; count: number }>
  whyNow: string
  totalCount: number
  countThisWeek: number
  countPreviousWeek: number
  delta: number
  deltaPct: number
  trend: TrendDirection
  weeklyCounts: number[]
  uniqueSenders: number
  uniqueSendersThisWeek: number
  representativeEmails: RepresentativeEmail[]
}

type RiskItem = {
  emailId: string
  riskLevel: RiskLevel
  score: number
  issue: string
  reasonTags: string[]
  receivedAt: string
  receivedDisplay: string
  subject: string
  body: string
  fromName: string
  channel: string
  topicId: string | null
}

type DashboardAnalysis = {
  generatedAt: string
  methodology: {
    topicMethod: string
    riskMethod: string
    llmUse: string
  }
  datasetSummary: {
    totalEmails: number
    dateRangeDisplay: string
    lastUpdatedDisplay: string
    currentWeek: {
      label: string
      count: number
    }
    previousWeek: {
      label: string
      count: number
    }
    currentWeekDeltaPct: number
    risingTopicCount: number
    highRiskCount: number
    previousHighRiskCount: number
  }
  topics: TopicSummary[]
  trendRows: Array<Record<string, number | string>>
  riskItems: RiskItem[]
  allRiskItemCount: number
  qualityChecks: {
    processedAllEmails: boolean
    expectedDateStart: boolean
    expectedDateEnd: boolean
  }
}

const analysis = analysisJson as DashboardAnalysis

const TOPIC_COLORS = ['#0f8b8d', '#2563eb', '#f97316', '#7c3aed', '#16a34a', '#64748b']

function formatSigned(value: number, suffix = '') {
  if (value > 0) {
    return `+${value}${suffix}`
  }
  return `${value}${suffix}`
}

function Sparkline({ values, color = '#0f8b8d' }: { values: number[]; color?: string }) {
  const width = 112
  const height = 32
  const max = Math.max(...values, 1)
  const min = Math.min(...values)
  const range = Math.max(max - min, 1)
  const points = values.map((value, index) => {
    const x = (index / Math.max(values.length - 1, 1)) * width
    const y = height - ((value - min) / range) * (height - 8) - 4
    return `${x.toFixed(1)},${y.toFixed(1)}`
  })

  return (
    <svg className="sparkline" viewBox={`0 0 ${width} ${height}`} aria-hidden="true">
      <polyline points={points.join(' ')} fill="none" stroke={color} strokeWidth="2.4" strokeLinecap="round" />
      {points.map((point) => {
        const [cx, cy] = point.split(',')
        return <circle key={point} cx={cx} cy={cy} r="2.4" fill={color} />
      })}
    </svg>
  )
}

function Delta({ value, percent }: { value: number; percent?: boolean }) {
  const isUp = value > 0
  const isFlat = value === 0
  const Icon = isUp ? ArrowUpRight : ArrowDownRight
  return (
    <span className={`delta ${isUp ? 'up' : isFlat ? 'flat' : 'down'}`}>
      {!isFlat && <Icon size={15} strokeWidth={2.4} />}
      {formatSigned(value, percent ? '%' : '')}
    </span>
  )
}

function KpiCard({
  icon,
  label,
  value,
  subcopy,
  delta,
  tone = 'teal',
}: {
  icon: ReactNode
  label: string
  value: string | number
  subcopy: string
  delta: string
  tone?: 'teal' | 'red'
}) {
  return (
    <section className="kpi-card" aria-label={label}>
      <div className={`kpi-icon ${tone}`}>{icon}</div>
      <div>
        <p className="kpi-label">{label}</p>
        <div className={`kpi-value ${tone}`}>{value}</div>
        <p className="kpi-subcopy">
          {subcopy} <span>{delta}</span>
        </p>
      </div>
    </section>
  )
}

function RiskBadge({ level }: { level: RiskLevel }) {
  return <span className={`risk-badge ${level.toLowerCase()}`}>{level}</span>
}

function App() {
  const [selectedTopicId, setSelectedTopicId] = useState(analysis.topics[0]?.id ?? '')
  const [selectedRiskId, setSelectedRiskId] = useState(analysis.riskItems[0]?.emailId ?? '')
  const [showRiskDetail, setShowRiskDetail] = useState(false)
  const [showAllRiskItems, setShowAllRiskItems] = useState(false)

  const selectedTopic = useMemo(
    () => analysis.topics.find((topic) => topic.id === selectedTopicId) ?? analysis.topics[0],
    [selectedTopicId],
  )
  const selectedRisk = useMemo(
    () => analysis.riskItems.find((item) => item.emailId === selectedRiskId) ?? analysis.riskItems[0],
    [selectedRiskId],
  )

  const currentWeekDelta = analysis.datasetSummary.currentWeek.count - analysis.datasetSummary.previousWeek.count
  const currentWeekDeltaLabel = `${formatSigned(currentWeekDelta)} vs last week`
  const highRiskDelta = analysis.datasetSummary.highRiskCount - analysis.datasetSummary.previousHighRiskCount
  const visibleRiskItems = showAllRiskItems ? analysis.riskItems : analysis.riskItems.slice(0, 6)

  return (
    <div className="app-shell">
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark">
            <Target size={28} strokeWidth={2.3} />
          </div>
          <div>
            <h1>Feedback Radar</h1>
            <p>Ops dashboard for citizen feedback triage</p>
          </div>
        </div>
        <div className="dataset-scope">
          <Database size={17} />
          <span>
            {analysis.datasetSummary.totalEmails} emails · {analysis.datasetSummary.dateRangeDisplay}
          </span>
        </div>
        <div className="updated">
          <Clock3 size={17} />
          Last updated {analysis.datasetSummary.lastUpdatedDisplay}
        </div>
      </header>

      <main>
        <section className="kpi-grid" aria-label="Dashboard summary">
          <KpiCard
            icon={<Mail size={30} strokeWidth={2.1} />}
            label="This week"
            value={analysis.datasetSummary.currentWeek.count}
            subcopy={`${analysis.datasetSummary.currentWeek.label}`}
            delta={currentWeekDeltaLabel}
          />
          <KpiCard
            icon={<TrendingUp size={30} strokeWidth={2.1} />}
            label="Rising topics"
            value={analysis.datasetSummary.risingTopicCount}
            subcopy="Clustered from email text"
            delta="current week vs previous"
          />
          <KpiCard
            icon={<ShieldAlert size={31} strokeWidth={2.1} />}
            label="High-risk"
            value={analysis.datasetSummary.highRiskCount}
            subcopy={`vs last week ${analysis.datasetSummary.previousHighRiskCount}`}
            delta={formatSigned(highRiskDelta)}
            tone="red"
          />
        </section>

        <section className="dashboard-grid">
          <section className="panel topics-panel">
            <div className="panel-heading">
              <div>
                <h2>Top topics this week</h2>
                <p>Ranked by {analysis.datasetSummary.currentWeek.label} volume and movement</p>
              </div>
              <span className="method-pill">TF-IDF clusters</span>
            </div>

            <div className="topic-table">
              <div className="topic-row topic-head">
                <span>#</span>
                <span>Topic</span>
                <span>This week</span>
                <span>WoW</span>
                <span>Why now</span>
                <span>Trend</span>
              </div>
              {analysis.topics.map((topic, index) => (
                <button
                  className={`topic-row ${topic.id === selectedTopic.id ? 'selected' : ''}`}
                  key={topic.id}
                  type="button"
                  onClick={() => setSelectedTopicId(topic.id)}
                >
                  <span className="rank">{topic.rank}</span>
                  <span className="topic-name">
                    <span className="topic-dot" style={{ background: TOPIC_COLORS[index] }} />
                    {topic.label}
                  </span>
                  <strong>{topic.countThisWeek}</strong>
                  <Delta value={topic.deltaPct} percent />
                  <span className="why-now">{topic.whyNow}</span>
                  <Sparkline values={topic.weeklyCounts} color={TOPIC_COLORS[index]} />
                </button>
              ))}
            </div>
          </section>

          <section className="panel action-panel">
            <div className="panel-heading">
              <div>
                <h2>Act on now</h2>
                <p>Top scored items with explicit risk signals</p>
              </div>
              <button className="link-label" type="button" onClick={() => setShowAllRiskItems((value) => !value)}>
                {showAllRiskItems ? 'Show top 6' : `View all (${analysis.allRiskItemCount})`}
              </button>
            </div>

            <div className={`risk-list ${showAllRiskItems ? 'expanded' : ''}`}>
              {visibleRiskItems.map((item) => (
                <button
                  className={`risk-row ${item.emailId === selectedRisk.emailId ? 'selected' : ''}`}
                  key={item.emailId}
                  type="button"
                  onClick={() => {
                    setSelectedRiskId(item.emailId)
                    setShowRiskDetail(true)
                    if (item.topicId) {
                      setSelectedTopicId(item.topicId)
                    }
                  }}
                >
                  <RiskBadge level={item.riskLevel} />
                  <span className="risk-id">{item.emailId}</span>
                  <span className="risk-issue">{item.issue}</span>
                  <span className="risk-tags">
                    {item.reasonTags.slice(0, 2).map((tag) => (
                      <span key={tag}>{tag}</span>
                    ))}
                  </span>
                  <span className="risk-date">{item.receivedDisplay}</span>
                </button>
              ))}
            </div>

            {showRiskDetail && (
              <div className="selected-risk">
                <div>
                  <p className="eyebrow">Selected urgent item</p>
                  <h3>{selectedRisk.subject}</h3>
                </div>
                <p>{selectedRisk.body}</p>
                <div className="risk-evidence" aria-label="Risk evidence">
                  <span>Risk score {selectedRisk.score}</span>
                  {selectedRisk.reasonTags.map((tag) => (
                    <span key={tag}>{tag}</span>
                  ))}
                </div>
                <div className="selected-risk-meta">
                  <RiskBadge level={selectedRisk.riskLevel} />
                  <span>{selectedRisk.emailId}</span>
                  <span>{selectedRisk.fromName}</span>
                  <span>{selectedRisk.receivedDisplay}</span>
                </div>
              </div>
            )}
          </section>

          <section className="panel trend-panel">
            <div className="panel-heading">
              <div>
                <h2>Topics over time</h2>
                <p>Eight weekly windows from the full dataset</p>
              </div>
              <BarChart3 size={21} />
            </div>

            <div className="trend-legend" aria-label="Select trend topic">
              {analysis.topics.map((topic, index) => (
                <button
                  key={topic.id}
                  className={topic.id === selectedTopic.id ? 'active' : ''}
                  type="button"
                  onClick={() => setSelectedTopicId(topic.id)}
                >
                  <span style={{ background: TOPIC_COLORS[index] }} />
                  {topic.label}
                </button>
              ))}
            </div>

            <div className="chart-wrap">
              <ResponsiveContainer width="100%" height={300}>
                <LineChart data={analysis.trendRows} margin={{ top: 12, right: 18, left: -18, bottom: 2 }}>
                  <CartesianGrid stroke="#e2e8f0" vertical={false} />
                  <XAxis dataKey="week" tick={{ fontSize: 12, fill: '#475569' }} axisLine={false} tickLine={false} />
                  <YAxis tick={{ fontSize: 12, fill: '#475569' }} axisLine={false} tickLine={false} />
                  <Tooltip
                    contentStyle={{
                      border: '1px solid #cbd5e1',
                      borderRadius: 8,
                      boxShadow: '0 12px 24px rgba(15, 23, 42, 0.08)',
                    }}
                  />
                  {analysis.topics.map((topic, index) => (
                    <Line
                      key={topic.id}
                      type="monotone"
                      dataKey={topic.id}
                      name={topic.label}
                      stroke={TOPIC_COLORS[index]}
                      strokeWidth={topic.id === selectedTopic.id ? 3.2 : 2}
                      dot={{ r: topic.id === selectedTopic.id ? 4 : 3 }}
                      activeDot={{ r: 6, onClick: () => setSelectedTopicId(topic.id) }}
                      opacity={topic.id === selectedTopic.id ? 1 : 0.45}
                      onClick={() => setSelectedTopicId(topic.id)}
                    />
                  ))}
                </LineChart>
              </ResponsiveContainer>
            </div>
          </section>

          <section className="panel detail-panel">
            <div className="panel-heading">
              <div>
                <h2>Topic detail: {selectedTopic.label}</h2>
                <p>Cluster evidence, keywords, and representative emails</p>
              </div>
              <ExternalLink size={18} />
            </div>

            <div className="detail-grid">
              <div className="glance">
                <p className="eyebrow">At a glance</p>
                <div className="glance-metric">
                  <strong>{selectedTopic.countThisWeek}</strong>
                  <span>emails this week</span>
                </div>
                <div className="glance-metric">
                  <strong>
                    <Delta value={selectedTopic.deltaPct} percent />
                  </strong>
                  <span>vs previous week ({selectedTopic.countPreviousWeek})</span>
                </div>
                <div className="glance-metric">
                  <strong>{selectedTopic.uniqueSendersThisWeek}</strong>
                  <span>unique senders this week</span>
                </div>
              </div>

              <div className="keywords">
                <p className="eyebrow">Top keywords</p>
                {(selectedTopic.keywordCounts.length
                  ? selectedTopic.keywordCounts
                  : selectedTopic.keywords.map((keyword) => ({ keyword, count: 0 }))
                )
                  .slice(0, 6)
                  .map(({ keyword, count }) => (
                    <span key={keyword}>
                      {keyword}
                      <small>{count}</small>
                  </span>
                  ))}
              </div>

              <div className="representative">
                <p className="eyebrow">Representative emails</p>
                {selectedTopic.representativeEmails.slice(0, 3).map((email) => (
                  <article key={email.id}>
                    <div>
                      <strong>{email.id}</strong>
                      <span>{email.receivedDisplay}</span>
                    </div>
                    <h3>{email.subject}</h3>
                    <p>{email.body}</p>
                  </article>
                ))}
              </div>
            </div>
          </section>
        </section>
      </main>

    </div>
  )
}

export default App
