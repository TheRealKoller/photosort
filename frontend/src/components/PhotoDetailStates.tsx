import { Link } from 'react-router'

import { PhotoDetailStage } from './PhotoDetailStage'
import { Button } from './ui/button'

interface PhotoDetailStatesProps {
  status: 'loading' | 'locating' | 'error' | 'completed' | 'not-in-filter' | 'not-in-project'
  errorText: string
  onRetry: () => void
  gridPath: string
  /** Dasselbe Foto ohne Filter - nur bei aktivem Filter, sonst `null`. */
  unfilteredPath: string | null
  selectionPath: string
}

export function PhotoDetailStates({
  status,
  errorText,
  onRetry,
  gridPath,
  unfilteredPath,
  selectionPath,
}: PhotoDetailStatesProps) {
  if (status === 'completed') {
    return (
      <div className="flex flex-col items-start gap-3">
        <p role="status" className="text-text-h">
          Fertig! Keine weiteren unbewerteten Fotos.
        </p>
        <div className="flex flex-wrap gap-3">
          <Button asChild variant="secondary">
            <Link to={gridPath}>Zurück zum Grid</Link>
          </Button>
          <Button asChild variant="secondary">
            <Link to={selectionPath}>Zur Endauswahl</Link>
          </Button>
        </div>
      </div>
    )
  }

  if (status === 'not-in-filter') {
    return (
      <div className="flex flex-col items-start gap-3">
        <p role="status" className="text-text">
          Foto nicht in der aktuellen Auswahl gefunden.
        </p>
        <div className="flex flex-wrap gap-3">
          {unfilteredPath !== null && (
            <Button asChild variant="secondary">
              <Link to={unfilteredPath}>Ohne Filter öffnen</Link>
            </Button>
          )}
          <Button asChild variant="ghost">
            <Link to={gridPath}>Zurück zum Grid</Link>
          </Button>
        </div>
      </div>
    )
  }

  if (status === 'not-in-project') {
    return (
      <div className="flex flex-col items-start gap-3">
        <p role="status" className="text-text">
          Dieses Foto gibt es in diesem Projekt nicht.
        </p>
        <Button asChild variant="secondary">
          <Link to={gridPath}>Zurück zum Grid</Link>
        </Button>
      </div>
    )
  }

  /* Der Rahmen der Buehne steht in ALLEN Ladezustaenden und im Fehler - ladend und fehler zeigen
     ihn mit Platzhalter bzw. `Alert` in der Fotoflaeche statt eines vorgezogenen Satzes. Sonst
     springt die Seite beim Eintreffen der Daten. Die Handler zeigen in diesen Zustaenden ins Leere
     und sind deshalb leer: die Buehne sperrt Bewertung und Navigation ohnehin selbst.

     Die Suchmeldung steht in einer STAENDIG eingehaengten Live-Region, die nur waehrend der Suche
     Text traegt: Eine erst mit dem Text eingehaengte Region liest ein Screenreader nicht vor. */
  return (
    <div className="flex flex-col gap-4">
      <PhotoDetailStage
        status={status === 'error' ? 'error' : 'loading'}
        counter={null}
        photoId={null}
        altText=""
        errorText={errorText}
        onRetry={onRetry}
        currentStatus={null}
        favorite={false}
        onToggle={() => {}}
        onToggleFavorite={() => {}}
        ratingDisabled
        ratingBusy={false}
        onPrev={() => {}}
        onNext={() => {}}
        prevDisabled
        nextDisabled
      />
      {/* Meldung und Rückweg teilen einen Behälter ohne Lücke: Die leere Region hat so weder
          Text noch Höhe. */}
      <div className="flex flex-col items-start">
        <p role="status" className="text-sm text-text not-empty:mb-4">
          {status === 'locating' ? 'Foto wird gesucht …' : ''}
        </p>
        <Button asChild variant="ghost">
          <Link to={gridPath}>Zurück zum Grid</Link>
        </Button>
      </div>
    </div>
  )
}
