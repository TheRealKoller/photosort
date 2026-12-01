import { describe, expect, it } from 'vitest'

import {
  exportRawSummary,
  exportStatusTag,
  failedCompanionsTitle,
  failedCounterSuffix,
  failedPhotosTitle,
  photoCountLabel,
  rawFileCountLabel,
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

describe('exportTexts: RAW-Zeile', () => {
  it('nennt die RAW-Zahl in Einzahl und Mehrzahl', () => {
    expect(rawFileCountLabel(0)).toBe('keine RAW-Dateien')
    expect(rawFileCountLabel(1)).toBe('1 RAW-Datei')
    expect(rawFileCountLabel(12)).toBe('12 RAW-Dateien')
  })

  it('setzt die RAW-Zeile aus Wahl, Zählern und Zustand zusammen', () => {
    expect(
      exportRawSummary({
        include_raw: false,
        raw_count: 0,
        raw_exported_count: 0,
        status: 'success',
      }),
    ).toBe('Ohne RAW-Dateien')
    expect(
      exportRawSummary({
        include_raw: true,
        raw_count: 3,
        raw_exported_count: 2,
        status: 'success',
      }),
    ).toBe('2 von 3 RAW-Dateien mitgenommen')
    expect(
      exportRawSummary({
        include_raw: true,
        raw_count: 1,
        raw_exported_count: 1,
        status: 'success',
      }),
    ).toBe('1 von 1 RAW-Datei mitgenommen')
    expect(
      exportRawSummary({
        include_raw: true,
        raw_count: 0,
        raw_exported_count: 0,
        status: 'success',
      }),
    ).toBe('Mit RAW-Dateien — keine gefunden')
    expect(
      exportRawSummary({
        include_raw: true,
        raw_count: 0,
        raw_exported_count: 0,
        status: 'cancelled',
      }),
    ).toBe('Mit RAW-Dateien')
  })

  it('nennt Begleitdateien in beiden Zahlformen', () => {
    expect(failedCompanionsTitle(1)).toBe(
      '1 RAW- oder Bearbeitungsdatei konnte nicht übertragen werden',
    )
    expect(failedCompanionsTitle(2)).toBe(
      '2 RAW- oder Bearbeitungsdateien konnten nicht übertragen werden',
    )
  })
})
