import copy
import json

from tests.support import GalleryTest, plan_sections, save_programme, sign_programme


class EditorialTests(GalleryTest):
    def test_t1_codepoint_offsets_and_downstream_release(self):
        revision, draft = save_programme(self.site, self.sample)
        proof, approval, release = sign_programme(self.site, draft)
        ref_a = {'interview_id': 'H01', 'revision': revision['revision'], 'segment_id': '甲'}
        ref_b = {'interview_id': 'H01', 'revision': revision['revision'], 'segment_id': '乙'}
        expected = {
            'body': '等 船𠮷\n\n我 到了\n\n等 船𠮷\n我 到了',
            'sections': [
                {'section_id': 's2', 'title': '候船', 'body': '等 船𠮷', 'start': 0, 'end': 4, 'citations': [ref_b]},
                {'section_id': 's1', 'title': '到达', 'body': '我 到了', 'start': 6, 'end': 10, 'citations': [ref_a]},
                {'section_id': 's3', 'title': '渡口回声', 'body': '等 船𠮷\n我 到了', 'start': 12, 'end': 21,
                 'citations': [ref_b, ref_a]},
            ],
        }
        actual = {key: proof[key] for key in expected}
        self.assertEqual(actual, expected)
        for section in actual['sections']:
            self.assertEqual(actual['body'][section['start']:section['end']], section['body'])
        self.assertEqual(approval['proof_id'], proof['proof_id'])
        self.assertEqual(self.site.get_json(f"/api/proofs/{proof['proof_id']}"), proof)
        proof_page = self.site.request(f"/desk/proofs/{proof['proof_id']}")
        self.assertIn('H01 / r1 / 乙', proof_page.body)
        self.assertIn('[12, 21)', proof_page.body)
        self.assertIn('等 船𠮷\n我 到了', proof_page.body)
        current = self.site.get_json(self.api + '/current')
        reading = self.site.post_json('/api/reading', {'release_id': current['release_id']})
        downstream_expected = {'archive': expected, 'first_section': expected['sections'][0]}
        archive = self.site.get_json(f"/api/releases/{release['release_id']}")
        downstream_actual = {
            'archive': {key: archive[key] for key in expected}, 'first_section': reading['next_section'],
        }
        self.assertEqual(current, release)
        self.assertEqual(downstream_actual, downstream_expected)
        print('POINTWISE_SCENARIO ' + json.dumps({
            'case_id': 'T1.codepoint_offsets',
            'input': {'interview': self.sample['interview'], 'draft': draft},
            'expected': expected, 'actual': actual,
            'downstream_expected': downstream_expected, 'downstream_actual': downstream_actual,
            'code_paths': ['app/proof/compose.py', 'app/proof/positions.py', 'app/release/publish.py',
                           'app/release/readback.py', 'app/reading/progress.py'],
            'oracle': '手算四、四、九个正文码点并加入两个节间换行，分别核对原段编号和发行及开程应答。',
        }, ensure_ascii=False))

    def test_t1_intake_invalid_and_exact_text(self):
        intake = self.site.request('/desk/intake').form('intake')
        for segments in [
            [{'segment_id': 'a', 'body': '证言'}, {'segment_id': 'a', 'body': '重复'}],
            [{'segment_id': 'a', 'body': ''}], [{'segment_id': 'a'}],
            [{'segment_id': 'a', 'body': 7}],
        ]:
            with self.subTest(segments=segments):
                self.site.submit(intake, {'interview_id': 'FORM', 'segments': json.dumps(segments)}, status=422)
                self.site.get_json('/api/interviews/FORM/1', status=404)
        segments = [{'segment_id': 'b', 'body': '  原文\n𠮷 '}, {'segment_id': 'a', 'body': ' <原话>& '}]
        page = self.site.submit(intake, {'interview_id': 'FORM', 'segments': json.dumps(segments)})
        self.assertIn('&lt;原话&gt;&amp;', page.body)
        stored = self.site.get_json('/api/interviews/FORM/1')
        self.assertEqual(stored['segments'], segments)
        self.assertEqual(self.site.request('/desk/sources/FORM/1').body, page.body)

    def test_t1_pinned_revision(self):
        old, draft = save_programme(self.site, self.sample)
        newer = self.site.post_json('/api/interviews', {
            'interview_id': old['interview_id'],
            'segments': [{'segment_id': '乙', 'body': '等 新船𠮷'}, {'segment_id': '甲', 'body': '我 到了'}],
        })
        self.assertNotEqual(old['revision'], newer['revision'])
        self.assertEqual(self.site.get_json(f"/api/interviews/H01/{old['revision']}"), old)
        proof = self.site.post_json(self.api + '/proofs', {'version': draft['version']})
        first = proof['sections'][0]
        self.assertEqual(first['body'], '等 船𠮷')
        self.assertEqual(first['citations'], [{'interview_id': 'H01', 'revision': old['revision'], 'segment_id': '乙'}])

    def test_t1_empty_proof_and_repeated_citation(self):
        self.site.post_json(self.api + '/proofs', {'version': 0}, status=422)
        empty = self.site.post_json(self.api + '/draft', {'version': 0, 'sections': []})
        self.site.post_json(self.api + '/proofs', {'version': empty['version']}, status=422)
        old = self.site.post_json('/api/interviews', self.sample['interview'])
        sections = plan_sections(self.sample, old)
        repeat = copy.deepcopy(sections[0])
        repeat['citations'] *= 2
        draft = self.site.post_json(self.api + '/draft', {'version': empty['version'], 'sections': [repeat]})
        proof = self.site.post_json(self.api + '/proofs', {'version': draft['version']})
        self.assertEqual(proof['body'], '等 船𠮷\n等 船𠮷')
        self.assertEqual(proof['sections'][0]['citations'], repeat['citations'])

    def test_t2_atomic_edit(self):
        _, draft = save_programme(self.site, self.sample)
        revision = draft['version']
        form = self.site.request(self.desk + '/draft').form('draft')
        self.assertEqual(form.fields['version'], str(revision))
        broken = copy.deepcopy(draft['sections'])
        broken[0], broken[1] = broken[1], broken[0]
        broken[-1]['citations'][-1]['segment_id'] = '未登记的段'
        self.site.submit(form, {'sections': json.dumps(broken)}, status=422)
        self.assertEqual(self.site.get_json(self.api + '/draft'), draft)
        self.assertEqual(self.site.get_json(self.api + f'/draft/{revision}'), draft)
        self.site.get_json(self.api + f'/draft/{revision + 1}', status=404)
        proof = self.site.post_json(self.api + '/proofs', {'version': revision})
        self.assertEqual([s['section_id'] for s in proof['sections']], ['s2', 's1', 's3'])
        self.assertEqual([s['citations'] for s in proof['sections']], [s['citations'] for s in draft['sections']])

    def test_t2_stale_version_and_duplicate_section(self):
        initial = self.site.request(self.desk + '/draft').form('draft')
        _, draft = save_programme(self.site, self.sample)
        payload = {'sections': json.dumps(list(reversed(draft['sections'])))}
        self.site.submit(initial, payload, status=409)
        form = self.site.request(self.desk + '/draft').form('draft')
        duplicate = [draft['sections'][0], draft['sections'][0]]
        self.site.submit(form, {'sections': json.dumps(duplicate)}, status=422)
        self.assertEqual(self.site.get_json(self.api + '/draft'), draft)
        saved = self.site.submit(form, payload)
        self.assertIn('已保存', saved.body)
        self.assertEqual(self.site.get_json(self.api + '/draft')['version'], draft['version'] + 1)
        self.assertEqual(self.site.get_json(self.api + f"/draft/{draft['version']}"), draft)
