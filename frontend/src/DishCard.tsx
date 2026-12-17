import { useState } from 'react'
import { api, type MenuItem } from './api'

const STEP_LABEL: Record<string, string> = {
  pending: 'Waiting…',
  searching: 'Searching for photos…',
  verifying: 'Checking photos…',
  generating: 'Generating with AI…',
}

interface Props {
  item: MenuItem
  currency: string | null
  preview: boolean
  onChange: (item: MenuItem) => void
}

export default function DishCard({ item, currency, preview, onChange }: Props) {
  const [editing, setEditing] = useState(false)
  const [draft, setDraft] = useState({ name: '', description: '', price: '' })
  const [error, setError] = useState<string | null>(null)
  const working = item.status in STEP_LABEL

  async function run(p: Promise<MenuItem>) {
    setError(null)
    try {
      onChange(await p)
    } catch (e) {
      setError((e as Error).message)
    }
  }

  function startEdit() {
    setDraft({ name: item.name, description: item.description ?? '', price: item.price ?? '' })
    setEditing(true)
  }

  async function save() {
    await run(api.updateItem(item.id, draft))
    setEditing(false)
  }

  const price = item.price && (currency && !item.price.includes(currency) ? `${currency} ${item.price}` : item.price)

  return (
    <article className={`dish ${working ? 'working' : ''}`}>
      <div className="dish-image">
        {item.image_url ? (
          <img src={item.image_url} alt={item.name} loading="lazy" />
        ) : (
          <div className="dish-placeholder">
            {working ? (
              <>
                <span className="spinner" />
                {STEP_LABEL[item.status]}
              </>
            ) : (
              'No image'
            )}
          </div>
        )}
        {!preview && item.image_url && (
          <span className={`badge badge-${item.image_source}`}>
            {item.image_source === 'generated' ? 'AI generated' : 'Photo found'}
          </span>
        )}
        {working && item.image_url && <div className="dish-overlay"><span className="spinner" /></div>}
      </div>

      <div className="dish-body">
        {editing ? (
          <div className="edit">
            <input value={draft.name} onChange={(e) => setDraft({ ...draft, name: e.target.value })} placeholder="Name" />
            <input value={draft.price} onChange={(e) => setDraft({ ...draft, price: e.target.value })} placeholder="Price" />
            <textarea
              value={draft.description}
              onChange={(e) => setDraft({ ...draft, description: e.target.value })}
              placeholder="Description"
              rows={3}
            />
            <div className="row">
              <button onClick={save}>Save</button>
              <button className="secondary" onClick={() => setEditing(false)}>Cancel</button>
            </div>
          </div>
        ) : (
          <>
            <div className="dish-title">
              <h3>{item.name}</h3>
              {price && <span className="price">{price}</span>}
            </div>
            {item.description && <p className="dish-desc">{item.description}</p>}
          </>
        )}

        {!preview && !editing && (
          <>
            {(item.error || item.verify_reason) && (
              <p className={`dish-note ${item.status === 'failed' || item.image_source === 'none' ? 'bad' : ''}`}>
                {item.error ?? item.verify_reason}
                {item.verify_score !== null && !item.error && ` (score ${item.verify_score}/10)`}
              </p>
            )}
            {item.image_source === 'retrieved' && item.image_source_url && (
              <a className="dish-source" href={item.image_source_url} target="_blank" rel="noreferrer">
                Image source ↗
              </a>
            )}
            {error && <p className="dish-note bad">{error}</p>}
            <div className="dish-actions">
              <button className="link" disabled={working} onClick={() => run(api.retryItem(item.id, 'search'))}>
                Find again
              </button>
              <button className="link" disabled={working} onClick={() => run(api.retryItem(item.id, 'generate'))}>
                Generate with AI
              </button>
              <button className="link" disabled={working} onClick={startEdit}>Edit</button>
            </div>
          </>
        )}
      </div>
    </article>
  )
}
