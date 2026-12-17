import { useEffect, useRef, useState } from 'react'
import { ACCEPT, api, type MenuSummary } from './api'

const STATUS_LABEL: Record<string, string> = {
  queued: 'Queued',
  reading: 'Reading menu',
  finding_images: 'Finding images',
  done: 'Ready',
  failed: 'Failed',
}

export default function Home({ maxMb }: { maxMb: number }) {
  const [menus, setMenus] = useState<MenuSummary[]>([])
  const [error, setError] = useState<string | null>(null)
  const [uploading, setUploading] = useState(false)
  const [dragging, setDragging] = useState(false)
  const input = useRef<HTMLInputElement>(null)

  useEffect(() => {
    api.menus().then(setMenus).catch((e) => setError(e.message))
  }, [])

  async function upload(file: File) {
    setError(null)
    const ext = '.' + (file.name.split('.').pop() ?? '').toLowerCase()
    if (!ACCEPT.split(',').includes(ext)) {
      setError('Please upload a PDF, image (PNG/JPG/WEBP), Word (.docx) or text (.txt) file.')
      return
    }
    if (file.size > maxMb * 1024 * 1024) {
      setError(`That file is larger than ${maxMb} MB.`)
      return
    }
    setUploading(true)
    try {
      const menu = await api.upload(file)
      window.location.hash = `#/menu/${menu.id}`
    } catch (e) {
      setError((e as Error).message)
    } finally {
      setUploading(false)
    }
  }

  async function remove(id: number) {
    if (!confirm('Delete this menu and its saved images?')) return
    await api.deleteMenu(id)
    setMenus((m) => m.filter((x) => x.id !== id))
  }

  return (
    <div className="home">
      <section className="hero">
        <h1>Turn any menu into a visual menu</h1>
        <p>
          Upload a menu as a PDF, photo, Word document or text file. Each dish is read, matched with a
          real photo, and only generated with AI when no good photo is found.
        </p>
      </section>

      <div
        className={`dropzone ${dragging ? 'dragging' : ''} ${uploading ? 'busy' : ''}`}
        onClick={() => !uploading && input.current?.click()}
        onDragOver={(e) => {
          e.preventDefault()
          setDragging(true)
        }}
        onDragLeave={() => setDragging(false)}
        onDrop={(e) => {
          e.preventDefault()
          setDragging(false)
          const f = e.dataTransfer.files[0]
          if (f) upload(f)
        }}
      >
        <input
          ref={input}
          type="file"
          accept={ACCEPT}
          hidden
          onChange={(e) => {
            const f = e.target.files?.[0]
            if (f) upload(f)
            e.target.value = ''
          }}
        />
        <div className="dropzone-icon">⬆</div>
        <strong>{uploading ? 'Uploading…' : 'Drop a menu here or click to choose'}</strong>
        <span className="muted">PDF · PNG / JPG / WEBP · DOCX · TXT — up to {maxMb} MB</span>
      </div>
      {error && <div className="alert">{error}</div>}

      <ol className="steps">
        <li><b>Upload</b><span>PDF, image, DOCX or text</span></li>
        <li><b>Read</b><span>Vision AI extracts dishes &amp; prices</span></li>
        <li><b>Retrieve</b><span>Top 5 photos per dish</span></li>
        <li><b>Verify</b><span>AI picks the best match, or generates one</span></li>
        <li><b>Display</b><span>Your finished visual menu</span></li>
      </ol>

      {menus.length > 0 && (
        <section className="history">
          <h2>Recent menus</h2>
          <ul>
            {menus.map((m) => (
              <li key={m.id}>
                <a href={`#/menu/${m.id}`}>
                  <span className="history-name">{m.restaurant_name || m.filename}</span>
                  <span className="muted">
                    {m.source_type.toUpperCase()} · {m.item_count} dishes ·{' '}
                    {new Date(m.created_at).toLocaleString()}
                  </span>
                </a>
                <span className={`pill pill-${m.status}`}>{STATUS_LABEL[m.status] ?? m.status}</span>
                <button className="link danger" onClick={() => remove(m.id)}>Delete</button>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}
