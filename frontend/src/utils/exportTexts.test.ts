import { describe, expect, it } from 'vitest'

import {
  exportStatusTag,
  failedCounterSuffix,
  failedPhotosTitle,
  photoCountLabel,
} from './exportTexts'

describe('exportTexts', () => {
  it('benutzt den gemeinsamen Plural', () => {
    expect(photoCountLabel(1)).toBe('1 Foto')
    expect(photoCountLabel(2)).toBe('2 Fotos')
  })

  it('kennt die drei Fassungen der Fehlermeldung', () => {
    expect(failedPhotosTitle(3, 3)).toBe('Kein Foto konnte übertragen werden')
    expect(failedPhotosTitle(1, 3)).toBe('1 von 3 Fotos konnte nicht übertragen werden')
    expect(failedPhotosTitle(2, 3)).toBe('2 von 3 Fotos konnten nicht übertragen werden')
  })

  it('setzt den Zählerzusatz nur bei Teilfehlern passend', () => {
    expect(failedCounterSuffix(1)).toBe('· 1 Foto nicht übertragen')
    expect(failedCounterSuffix(4)).toBe('· 4 Fotos nicht übertragen')
  })

  it('nennt je beendetem Zustand ein Wort und einen Tonwert', () => {
    expect(exportStatusTag('success')).toEqual({ status: 'success', label: 'Abgeschlossen' })
    expect(exportStatusTag('failed')).toEqual({ status: 'failed', label: 'Fehlgeschlagen' })
    expect(exportStatusTag('cancelled')).toEqual({ status: 'cancelled', label: 'Abgebrochen' })
  })
})
