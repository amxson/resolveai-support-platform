import { useMemo, useState, type FormEvent } from 'react'
import { BookOpen, Edit3, Plus, Search, Trash2, X } from 'lucide-react'
import type { KnowledgeArticle, KnowledgeArticleInput } from '../types'

interface KnowledgeBaseViewProps {
  knowledge: KnowledgeArticle[]
  onCreateArticle: (payload: KnowledgeArticleInput) => Promise<void>
  onUpdateArticle: (
    articleId: string,
    payload: Partial<KnowledgeArticleInput>
  ) => Promise<void>
  onDeleteArticle: (articleId: string) => Promise<void>
}

export function KnowledgeBaseView({
  knowledge,
  onCreateArticle,
  onUpdateArticle,
  onDeleteArticle,
}: KnowledgeBaseViewProps) {
  const [search, setSearch] = useState('')
  const [categoryFilter, setCategoryFilter] = useState('All')
  const [drawerMode, setDrawerMode] = useState<'closed' | 'view' | 'edit' | 'create'>('closed')
  const [selected, setSelected] = useState<KnowledgeArticle | null>(null)
  const [confirmDelete, setConfirmDelete] = useState(false)
  const [busy, setBusy] = useState(false)

  const [form, setForm] = useState<KnowledgeArticleInput>({
    title: '',
    category: '',
    summary: '',
    content: '',
  })

  const categories = useMemo(
    () => ['All', ...Array.from(new Set(knowledge.map((a) => a.category))).sort()],
    [knowledge]
  )

  const filtered = useMemo(() => {
    const q = search.trim().toLowerCase()
    return knowledge.filter((article) => {
      if (categoryFilter !== 'All' && article.category !== categoryFilter) {
        return false
      }
      if (!q) return true
      return `${article.id} ${article.title} ${article.category} ${article.summary} ${article.content}`
        .toLowerCase()
        .includes(q)
    })
  }, [knowledge, search, categoryFilter])

  const openCreate = () => {
    setSelected(null)
    setConfirmDelete(false)
    setForm({ title: '', category: '', summary: '', content: '' })
    setDrawerMode('create')
  }

  const openArticle = (article: KnowledgeArticle) => {
    setSelected(article)
    setConfirmDelete(false)
    setForm({
      title: article.title,
      category: article.category,
      summary: article.summary,
      content: article.content,
    })
    setDrawerMode('view')
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault()
    setBusy(true)
    try {
      if (drawerMode === 'create') {
        await onCreateArticle(form)
        setDrawerMode('closed')
      } else if (drawerMode === 'edit' && selected) {
        await onUpdateArticle(selected.id, form)
        setSelected({ ...selected, ...form })
        setDrawerMode('view')
      }
    } finally {
      setBusy(false)
    }
  }

  const handleDelete = async () => {
    if (!selected) return
    if (!confirmDelete) {
      setConfirmDelete(true)
      return
    }
    setBusy(true)
    try {
      await onDeleteArticle(selected.id)
      setDrawerMode('closed')
      setSelected(null)
    } finally {
      setBusy(false)
    }
  }

  return (
    <div className="page-stack">
      <div className="kb-header-row">
        <div className="search-input kb-search">
          <Search size={14} />
          <input
            type="search"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search policy articles, categories, or clauses…"
            aria-label="Search knowledge base"
          />
        </div>

        <button type="button" className="btn btn-primary btn-sm" onClick={openCreate}>
          <Plus size={14} />
          <span>New Policy</span>
        </button>
      </div>

      <div className="category-pills" role="tablist" aria-label="Filter policies by category">
        {categories.map((cat) => (
          <button
            key={cat}
            type="button"
            className={`pill-filter ${categoryFilter === cat ? 'active' : ''}`}
            onClick={() => setCategoryFilter(cat)}
          >
            {cat}
          </button>
        ))}
      </div>

      {filtered.length === 0 ? (
        <div className="card empty-box">
          <BookOpen size={24} />
          <h3>No matching policies</h3>
          <p>Try a different keyword or add a new policy article for ticket retrieval.</p>
        </div>
      ) : (
        <section className="kb-cards-grid">
          {filtered.map((article) => (
            <article
              key={article.id}
              className="card kb-article-card"
              onClick={() => openArticle(article)}
              tabIndex={0}
              onKeyDown={(e) => {
                if (e.key === 'Enter' || e.key === ' ') {
                  e.preventDefault()
                  openArticle(article)
                }
              }}
            >
              <div className="kb-card-head">
                <span className="mono-id">{article.id}</span>
                <span className="kb-cat-tag">{article.category}</span>
              </div>
              <h3>{article.title}</h3>
              <p className="kb-summary">{article.summary}</p>
              <div className="kb-excerpt">{article.content}</div>
              <footer className="kb-card-foot">
                <span>Updated {article.updated_at}</span>
                <span className="mono-num">{article.usage_count} hits</span>
              </footer>
            </article>
          ))}
        </section>
      )}

      {drawerMode !== 'closed' && (
        <div className="drawer-backdrop" onClick={() => setDrawerMode('closed')}>
          <aside
            className="drawer-panel"
            role="dialog"
            aria-modal="true"
            aria-label="Policy inspector"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="drawer-head">
              <div>
                <span className="mono-id">
                  {drawerMode === 'create'
                    ? 'New Policy Article'
                    : `${selected?.id} · ${selected?.category}`}
                </span>
                <h2>
                  {drawerMode === 'create'
                    ? 'Create policy document'
                    : drawerMode === 'edit'
                      ? 'Edit policy document'
                      : selected?.title}
                </h2>
              </div>
              <button
                type="button"
                className="icon-btn"
                onClick={() => setDrawerMode('closed')}
                aria-label="Close drawer"
              >
                <X size={16} />
              </button>
            </div>

            {drawerMode === 'view' && selected ? (
              <div className="drawer-body">
                <div className="drawer-meta-strip">
                  <span>Updated {selected.updated_at}</span>
                  <span>·</span>
                  <span>Matched in {selected.usage_count} tickets</span>
                </div>
                <div className="drawer-section">
                  <h4>Summary</h4>
                  <p>{selected.summary}</p>
                </div>
                <div className="drawer-section">
                  <h4>Policy text</h4>
                  <div className="policy-full-text">{selected.content}</div>
                </div>
                <div className="drawer-actions">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() => setDrawerMode('edit')}
                  >
                    <Edit3 size={14} />
                    <span>Edit policy</span>
                  </button>
                  <button
                    type="button"
                    className={`btn btn-sm ${
                      confirmDelete ? 'btn-danger' : 'btn-ghost-danger'
                    }`}
                    disabled={busy}
                    onClick={() => void handleDelete()}
                  >
                    <Trash2 size={14} />
                    <span>{confirmDelete ? 'Confirm delete' : 'Delete'}</span>
                  </button>
                </div>
              </div>
            ) : (
              <form className="drawer-form" onSubmit={handleSubmit}>
                <label className="form-field">
                  <span>Title *</span>
                  <input
                    required
                    minLength={3}
                    maxLength={160}
                    value={form.title}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, title: e.target.value }))
                    }
                    placeholder="e.g. SSO SAML certificate rotation"
                  />
                </label>

                <label className="form-field">
                  <span>Category *</span>
                  <input
                    required
                    minLength={2}
                    maxLength={60}
                    value={form.category}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, category: e.target.value }))
                    }
                    placeholder="e.g. Account Access or Enterprise SSO"
                  />
                </label>

                <label className="form-field">
                  <span>Summary *</span>
                  <input
                    required
                    minLength={5}
                    maxLength={300}
                    value={form.summary}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, summary: e.target.value }))
                    }
                    placeholder="One-sentence scope for operators"
                  />
                </label>

                <label className="form-field">
                  <span>Policy content *</span>
                  <textarea
                    required
                    minLength={10}
                    maxLength={10000}
                    rows={8}
                    value={form.content}
                    onChange={(e) =>
                      setForm((prev) => ({ ...prev, content: e.target.value }))
                    }
                    placeholder="Full policy clauses indexed by the Knowledge Base Agent…"
                  />
                </label>

                <div className="drawer-actions">
                  <button
                    type="button"
                    className="btn btn-secondary btn-sm"
                    onClick={() =>
                      selected ? setDrawerMode('view') : setDrawerMode('closed')
                    }
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="btn btn-primary btn-sm"
                    disabled={busy}
                  >
                    {busy ? 'Saving…' : drawerMode === 'create' ? 'Create Policy' : 'Save Changes'}
                  </button>
                </div>
              </form>
            )}
          </aside>
        </div>
      )}
    </div>
  )
}
