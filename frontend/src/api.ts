export type ItemStatus = 'pending' | 'searching' | 'verifying' | 'generating' | 'done' | 'failed'
export type MenuStatus = 'queued' | 'reading' | 'finding_images' | 'done' | 'failed'

export interface MenuItem {
  id: number
  position: number
  section: string | null
  name: string
  description: string | null
  price: string | null
  status: ItemStatus
  error: string | null
  image_url: string | null
  image_source: 'retrieved' | 'generated' | 'none' | null
  image_source_url: string | null
  verify_score: number | null
  verify_reason: string | null
}

export interface Menu {
  id: number
  filename: string
  source_type: string
  restaurant_name: string | null
  currency: string | null
  status: MenuStatus
  error: string | null
  created_at: string
  items: MenuItem[]
}

export interface MenuSummary {
  id: number
  filename: string
  source_type: string
  restaurant_name: string | null
  status: MenuStatus
  created_at: string
  item_count: number
}

export interface Status {
  providers: Record<'reader' | 'verifier' | 'search' | 'generator', string>
  generated_today: number
  generation_cap: number
  max_upload_mb: number
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(path, init)
  if (!res.ok) {
    let detail = `${res.status} ${res.statusText}`
    try {
      const body = await res.json()
      if (typeof body.detail === 'string') detail = body.detail
    } catch {
      /* not JSON */
    }
    throw new Error(detail)
  }
  return res.status === 204 ? (undefined as T) : res.json()
}

export const api = {
  status: () => request<Status>('/api/status'),
  menus: () => request<MenuSummary[]>('/api/menus'),
  menu: (id: number) => request<Menu>(`/api/menus/${id}`),
  upload: (file: File) => {
    const form = new FormData()
    form.append('file', file)
    return request<Menu>('/api/menus', { method: 'POST', body: form })
  },
  retryMenu: (id: number) => request<Menu>(`/api/menus/${id}/retry`, { method: 'POST' }),
  deleteMenu: (id: number) => request<void>(`/api/menus/${id}`, { method: 'DELETE' }),
  retryItem: (id: number, mode: 'search' | 'generate') =>
    request<MenuItem>(`/api/items/${id}/retry?mode=${mode}`, { method: 'POST' }),
  updateItem: (id: number, body: Partial<Pick<MenuItem, 'name' | 'description' | 'price' | 'section'>>) =>
    request<MenuItem>(`/api/items/${id}`, {
      method: 'PATCH',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(body),
    }),
}

export const ACCEPT = '.pdf,.png,.jpg,.jpeg,.webp,.docx,.txt'
