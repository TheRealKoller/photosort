import type { ExportRunStatus } from '../api/types'
import type { ScanStatusLabel } from './scanStatus'

/** Der Abbruch VOR dem ersten Foto hat keinen Zielpfad - und nichts zu benennen. */
export const EXPORT_CANCELLED_BEFORE_START_TEXT =
  'Export abgebrochen, bevor ein Foto kopiert wurde.'

/** Der dauerhafte Hinweis nach einem Abbruch: PhotoSort räumt den Ordner nicht weg. */
export const EXPORT_FOLDER_STAYS_TEXT =
  'Der Ordner bleibt bestehen — PhotoSort löscht ihn nicht. Bei Bedarf in OpenCloud von Hand entfernen.'
/** Die Wörter und Zählformen der Export-Ergebnissicht - eine Stelle, kein Nachbau im Markup. */

export const EXPORT_HEADING = 'Export'
export const EXPORT_ARCHIVE_TRIGGER = 'Exporte anzeigen'
export const EXPORT_ARCHIVE_TITLE = 'Exporte'
export const EXPORT_ARCHIVE_DESCRIPTION =
  'Die Namen in einem Export stehen fest, seit er geplant wurde — spätere Änderungen an Events oder an der Quelle ändern sie nicht.'
export const EXPORT_ARCHIVE_CLOSE = 'Schließen'
export const EXPORT_ARCHIVE_LOADING = 'Exporte werden geladen…'
export const EXPORT_ARCHIVE_ERROR = 'Die Exporte konnten nicht geladen werden.'
export const EXPORT_ARCHIVE_EMPTY = 'Noch kein abgeschlossener Export.'
export const EXPORT_DETAIL_LOADING = 'Zuordnung wird geladen…'
export const EXPORT_DETAIL_ERROR = 'Die Zuordnung konnte nicht geladen werden.'
export const EXPORT_DETAIL_EMPTY = 'Für diesen Lauf wurde kein Foto geplant.'
export const EXPORT_FAILED_FALLBACK = 'Der Export ist fehlgeschlagen.'
export const EXPORT_PLAN_SHOW = 'Zuordnung anzeigen'
export const EXPORT_PLAN_HIDE = 'Zuordnung ausblenden'

/** Gemeinsamer Plural: `1 Foto` / `{n} Fotos`. */
export function photoCountLabel(count: number): string {
  return count === 1 ? '1 Foto' : `${count} Fotos`
}

/**
 * Die Überschrift der Meldung über nicht übertragene Fotos - drei Fassungen. `failed === total`
 * heißt: kein einziges Foto wurde kopiert; dann trägt die Meldung die Aussage allein.
 */
export function failedPhotosTitle(failed: number, total: number): string {
  if (failed === total) {
    return 'Kein Foto konnte übertragen werden'
  }
  if (failed === 1) {
    return `1 von ${total} Fotos konnte nicht übertragen werden`
  }
  return `${failed} von ${total} Fotos konnten nicht übertragen werden`
}

/** Der Zusatz an der Zählerzeile eines Laufs, nur bei `failed_count > 0`. */
export function failedCounterSuffix(failed: number): string {
  return failed === 1 ? '· 1 Foto nicht übertragen' : `· ${failed} Fotos nicht übertragen`
}

const STATUS_LABELS: Record<'success' | 'failed' | 'cancelled', string> = {
  success: 'Abgeschlossen',
  failed: 'Fehlgeschlagen',
  cancelled: 'Abgebrochen',
}

/** Statuswort UND Tonwert eines beendeten Laufs - der Ton trägt nie allein. */
export function exportStatusTag(status: ExportRunStatus): {
  status: ScanStatusLabel
  label: string
} {
  if (status === 'success' || status === 'failed' || status === 'cancelled') {
    return { status, label: STATUS_LABELS[status] }
  }
  return { status: 'running', label: 'Läuft' }
}
