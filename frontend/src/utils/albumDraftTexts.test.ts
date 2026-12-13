import { describe, expect, it } from 'vitest'

import { completeDayLabel } from './albumDraftTexts'

describe('completeDayLabel', () => {
  it('nennt beim offenen Tag die Handlung und den Tag', () => {
    expect(completeDayLabel('Donnerstag 20.07.2026', false)).toBe(
      'Tag abschließen: Donnerstag 20.07.2026',
    )
  })

  it('nennt beim erledigten Tag das Zurücknehmen', () => {
    expect(completeDayLabel('Donnerstag 20.07.2026', true)).toBe(
      'Erledigt zurücknehmen: Donnerstag 20.07.2026',
    )
  })
})
