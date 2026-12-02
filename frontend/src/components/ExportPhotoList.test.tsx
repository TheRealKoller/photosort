import { render, screen, within } from '@testing-library/react'
import { describe, expect, it } from 'vitest'

import type { ExportPhotoOut } from '../api/types'
import { ExportPhotoList } from './ExportPhotoList'

function photo(overrides: Partial<ExportPhotoOut> = {}): ExportPhotoOut {
  return {
    source_path: 'Quelle/a.jpg',
    destination_path: '2026-11-01/2026-11-01_001.jpg',
    kind: 'photo',
    copied: true,
    error: null,
    ...overrides,
  }
}

describe('ExportPhotoList', () => {
  it('gruppiert je Tagesordner in Serverreihenfolge und zählt je Gruppe', () => {
    render(
      <ExportPhotoList
        photos={[
          photo(),
          photo({
            source_path: 'Quelle/b.jpg',
            destination_path: '2026-11-01/2026-11-01_002_Split.jpg',
          }),
          photo({
            source_path: 'Quelle/c.jpg',
            destination_path: '2026-11-02/2026-11-02_001.jpg',
          }),
        ]}
      />,
    )

    const headings = screen.getAllByRole('heading', { level: 4 })
    expect(headings).toHaveLength(2)
    expect(headings[0]).toHaveTextContent('2026-11-01 · 2 Fotos')
    expect(headings[1]).toHaveTextContent('2026-11-02 · 1 Foto')
    expect(screen.getByText('2026-11-01_001.jpg')).toBeVisible()
    expect(screen.getByText('aus Quelle/a.jpg')).toBeVisible()
    expect(screen.queryByText('Übertragen')).not.toBeInTheDocument()
    expect(screen.queryByText('Nicht übertragen')).not.toBeInTheDocument()
  })

  it('nennt den Zustand nur auf nicht kopierten Zeilen und zeigt den Fehlertext nur bei Fehler', () => {
    render(
      <ExportPhotoList
        photos={[
          photo(),
          photo({
            destination_path: '2026-11-01/2026-11-01_002.jpg',
            copied: false,
            error: 'COPY fehlgeschlagen',
          }),
        ]}
      />,
    )

    expect(screen.queryByText('Übertragen')).not.toBeInTheDocument()
    expect(screen.getAllByText('Nicht übertragen')).toHaveLength(1)
    expect(screen.getByText('COPY fehlgeschlagen')).toBeVisible()
  })

  it('hält feindlichen Fehlertext als Textknoten und legt keinen Link auf eingefrorene Pfade', () => {
    const hostile = '<img src=x onerror=alert(1)>\n%0a\u202e'
    const { container } = render(
      <ExportPhotoList photos={[photo({ copied: false, error: hostile })]} />,
    )

    expect(container.textContent).toContain('<img src=x onerror=alert(1)>')
    expect(container.textContent).toContain('%0a')
    expect(container.querySelector('img')).toBeNull()
    expect(container.querySelector('a')).toBeNull()
    expect(within(container).getByText('Nicht übertragen')).toBeVisible()
  })
})

describe('ExportPhotoList: Begleitzeilen', () => {
  it('nennt die Art nur bei Begleitzeilen und zählt im Gruppenkopf nur Fotos', () => {
    render(
      <ExportPhotoList
        photos={[
          photo(),
          photo({
            kind: 'raw',
            source_path: 'Quelle/a.CR2',
            destination_path: '2026-11-01/2026-11-01_001.CR2',
          }),
          photo({
            kind: 'sidecar',
            source_path: 'Quelle/a.xmp',
            destination_path: '2026-11-01/2026-11-01_001.xmp',
          }),
        ]}
      />,
    )

    const heading = screen.getByRole('heading', { level: 4 })
    expect(heading).toHaveTextContent('2026-11-01 · 1 Foto · 1 RAW-Datei')
    expect(screen.getByText('RAW-Datei')).toBeVisible()
    expect(screen.getByText('Bearbeitungsdatei')).toBeVisible()
    expect(screen.getAllByText('RAW-Datei')).toHaveLength(1)
  })
})
