import { useCallback, useEffect, useMemo, useState } from 'react'
import { api, type Menu, type MenuItem } from './api'
import DishCard from './DishCard'

const ACTIVE_MENU = ['queued', 'reading', 'finding_images']
const ACTIVE_ITEM = ['pending', 'searching', 'verifying', 'generating']

export default function MenuView({ id }: { id: number }) {
  const [menu, setMenu] = useState<Menu | null>(null)
  const [error, setError] = useState<string | null>(null)
  const [preview, setPreview] = useState(false)

  const load = useCallback(() => {
    api.menu(id).then(setMenu).catch((e) => setError(e.message))
  }, [id])

  useEffect(load, [load])

  const busy =
    !!menu && (ACTIVE_MENU.includes(menu.status) || menu.items.some((i) => ACTIVE_ITEM.includes(i.status)))

  // Poll while anything is still being processed.
  useEffect(() => {
    if (!busy) return
    const t = setInterval(load, 2000)
    return () => clearInterval(t)
  }, [busy, load])

  const sections = useMemo(() => {
    const groups = new Map<string, MenuItem[]>()
    for (const item of menu?.items ?? []) {
      const key = item.section || 'Menu'
      groups.set(key, [...(groups.get(key) ?? []), item])
    }
    return [...groups.entries()]
  }, [menu])

  if (error) return <div className="alert">{error}</div>
  if (!menu) return <div className="muted center">Loading…</div>

  const done = menu.items.filter((i) => i.status === 'done' || i.status === 'failed').length
  const retrieved = menu.items.filter((i) => i.image_source === 'retrieved').length
  const generated = menu.items.filter((i) => i.image_source === 'generated').length
  const missing = menu.items.filter((i) => i.status === 'failed' || i.image_source === 'none').length

  function updateItem(updated: MenuItem) {
    setMenu((m) => m && { ...m, items: m.items.map((i) => (i.id === updated.id ? updated : i)) })
  }

  return (
    <div className="menu-view">
      <div className="menu-head">
        <div>
          <a href="#/" className="back">← All menus</a>
          <h1>{menu.restaurant_name || menu.filename}</h1>
          <p className="muted">
            {menu.source_type.toUpperCase()} · {menu.items.length} dishes
            {menu.status === 'done' && ` · ${retrieved} photos found · ${generated} AI generated`}
            {missing > 0 && ` · ${missing} need attention`}
          </p>
        </div>
        <div className="menu-actions">
          <label className="toggle">
            <input type="checkbox" checked={preview} onChange={(e) => setPreview(e.target.checked)} />
            Customer preview
          </label>
          {!busy && (
            <button
              className="secondary"
              onClick={() => {
                if (confirm('Read the menu again and redo every image?')) api.retryMenu(menu.id).then(setMenu)
              }}
            >
              Re-run all
            </button>
          )}
        </div>
      </div>

      <Progress menu={menu} done={done} />

      {menu.status === 'failed' && (
        <div className="alert">
          <strong>Processing failed:</strong> {menu.error}{' '}
          <button className="link" onClick={() => api.retryMenu(menu.id).then(setMenu)}>Retry</button>
        </div>
      )}

      {sections.map(([section, items]) => (
        <section key={section} className="menu-section">
          <h2>{section}</h2>
          <div className="grid">
            {items.map((item) => (
              <DishCard
                key={item.id}
                item={item}
                currency={menu.currency}
                preview={preview}
                onChange={(it) => {
                  updateItem(it)
                  if (ACTIVE_ITEM.includes(it.status)) setTimeout(load, 500)
                }}
              />
            ))}
          </div>
        </section>
      ))}
    </div>
  )
}

function Progress({ menu, done }: { menu: Menu; done: number }) {
  if (menu.status === 'done' || menu.status === 'failed') return null
  const total = menu.items.length
  const label =
    menu.status === 'queued'
      ? 'Waiting to start…'
      : menu.status === 'reading'
        ? 'Reading the menu with vision AI…'
        : `Finding images: ${done} of ${total} dishes`
  const pct = menu.status === 'finding_images' && total ? Math.round((done / total) * 100) : 8
  return (
    <div className="progress">
      <div className="progress-label">{label}</div>
      <div className="progress-bar">
        <div style={{ width: `${pct}%` }} />
      </div>
    </div>
  )
}
