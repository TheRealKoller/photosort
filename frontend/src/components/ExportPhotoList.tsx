import type { ExportPhotoOut } from '../api/types'
import { photoCountLabel } from '../utils/exportTexts'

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
 * Metadatum.
 */
export function ExportPhotoList({ photos }: { photos: ExportPhotoOut[] }) {
  return (
    <div className="flex flex-col gap-4">
      {groupByFolder(photos).map((group) => (
        <section key={group.folder} className="flex flex-col gap-2">
          <h4 className="text-sm text-text-h">
            <span className="font-mono">{group.folder}</span>
            <span className="text-text"> · {photoCountLabel(group.photos.length)}</span>
          </h4>
          <ul className="flex flex-col gap-3">
            {group.photos.map((photo) => (
              <li key={photo.destination_path} className="flex flex-col gap-1">
                <p className="break-all font-mono text-sm text-text-h">
                  {fileName(photo.destination_path)}
                </p>
                <p className="break-all font-mono text-sm text-text">aus {photo.source_path}</p>
                <p
                  className={
                    photo.copied ? 'text-sm text-text' : 'text-sm font-semibold text-text-h'
                  }
                >
                  {photo.copied ? 'Übertragen' : 'Nicht übertragen'}
                </p>
                {photo.error !== null && (
                  <p className="break-all text-sm text-text">{photo.error}</p>
                )}
              </li>
            ))}
          </ul>
        </section>
      ))}
    </div>
  )
}
