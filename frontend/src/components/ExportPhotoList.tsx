import type { ExportPhotoOut } from '../api/types'
import { EXPORT_KIND_LABELS, photoCountLabel, rawFileCountLabel } from '../utils/exportTexts'

/** Der Zielname innerhalb des Tagesordners - der Ordnername steht als Gruppenkopf. */
function fileName(destinationPath: string): string {
  const separator = destinationPath.indexOf('/')
  return separator === -1 ? destinationPath : destinationPath.slice(separator + 1)
}

function groupByFolder(photos: ExportPhotoOut[]): { folder: string; photos: ExportPhotoOut[] }[] {
  const groups = new Map<string, ExportPhotoOut[]>()
  for (const photo of photos) {
    const folder = photo.destination_path.split('/', 1)[0]
    const existing = groups.get(folder)
    if (existing === undefined) {
      groups.set(folder, [photo])
    } else {
      existing.push(photo)
    }
  }
  return [...groups.entries()].map(([folder, group]) => ({ folder, photos: group }))
}

/**
 * Die eingefrorene Zuordnung eines Laufs, gruppiert je Tagesordner und in Serverreihenfolge.
 *
 * Nichts wird nachgebaut: Zielname aus `destination_path`, Quelle aus `source_path`, Zustand als
 * Wort. `--text-muted` ist für die Quellzeile bewusst NICHT verwendet - sie trägt Inhalt, kein
 * Metadatum. Eine Begleitzeile trägt zusätzlich ihre Art als eigenes Wort unter dem Zielnamen;
 * Fotozeilen tragen kein Art-Wort. Der Gruppenkopf zählt nur Fotos und nennt RAW-Dateien getrennt.
 */
export function ExportPhotoList({ photos }: { photos: ExportPhotoOut[] }) {
  return (
    <div className="flex flex-col gap-4">
      {groupByFolder(photos).map((group) => {
        const photoCount = group.photos.filter((photo) => photo.kind === 'photo').length
        const rawCount = group.photos.filter((photo) => photo.kind === 'raw').length
        return (
          <section key={group.folder} className="flex flex-col gap-2">
            <h4 className="text-sm text-text-h">
              <span className="font-mono">{group.folder}</span>
              <span className="text-text"> · {photoCountLabel(photoCount)}</span>
              {rawCount > 0 && <span className="text-text"> · {rawFileCountLabel(rawCount)}</span>}
            </h4>
            <ul className="flex flex-col gap-3">
              {group.photos.map((photo) => {
                const kindLabel = EXPORT_KIND_LABELS[photo.kind]
                return (
                  <li key={photo.destination_path} className="flex flex-col gap-1">
                    <p className="break-all font-mono text-sm text-text-h">
                      {fileName(photo.destination_path)}
                    </p>
                    {kindLabel !== null && <p className="text-sm text-text">{kindLabel}</p>}
                    <p className="break-all font-mono text-sm text-text">aus {photo.source_path}</p>
                    {!photo.copied && (
                      <p className="text-sm font-semibold text-text-h">{'Nicht übertragen'}</p>
                    )}
                    {photo.error !== null && (
                      <p className="break-all text-sm text-text">{photo.error}</p>
                    )}
                  </li>
                )
              })}
            </ul>
          </section>
        )
      })}
    </div>
  )
}
