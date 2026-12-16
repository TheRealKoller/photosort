/** Die Obergrenze des Servers für Ids in Pfad und Query (`MAX_QUERY_POSITION`). */
const MAX_PHOTO_ID = 1_000_000_000

/**
 * Die Foto-Id aus der Adresse, streng gelesen: nur eine positive Dezimalzahl ohne Vorzeichen,
 * führende Null, Leerraum, Exponent oder Nachkommastellen, höchstens `MAX_PHOTO_ID`. Alles andere
 * ist `null` - `Number()` nähme `'1e3'`, `' 1'` und `'0x10'` als gültige Ids an und schickte sie
 * an den Server.
 */
export function parsePhotoId(raw: string | undefined): number | null {
  if (raw === undefined || !/^[1-9]\d{0,9}$/.test(raw)) {
    return null
  }
  const id = Number(raw)
  return id <= MAX_PHOTO_ID ? id : null
}
