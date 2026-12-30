import { DELETE_ACCOUNT } from '../delete-account/delete-account.text';
import { TextSection } from '../../components/text-sections/text-sections';
import { PRIVACY } from './privacy.text';

/** A sentence that is only in one language would tell people different things about their data. */
function shape(sections: TextSection[]) {
  return sections.map((s) => [s.text?.length ?? 0, s.list?.length ?? 0]);
}

describe('Privacy texts', () => {
  it('have the same parts in English and Arabic', () => {
    expect(shape(PRIVACY.ar)).toEqual(shape(PRIVACY.en));
    expect(shape(DELETE_ACCOUNT.ar.steps)).toEqual(shape(DELETE_ACCOUNT.en.steps));
    expect(shape(DELETE_ACCOUNT.ar.details)).toEqual(shape(DELETE_ACCOUNT.en.details));
  });
});
