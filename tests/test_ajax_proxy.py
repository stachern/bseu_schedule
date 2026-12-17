import json
import os
from unittest import TestCase, mock
from urllib.parse import parse_qs

from google.appengine.ext import testbed

GET_FORMS_ACT = '__id.22.main.inpFldsA.GetForms'
GET_GROUPS_ACT = '__id.23.main.inpFldsA.GetGroups'


class GAETestCase(TestCase):
    def setUp(self):
        self.testbed = testbed.Testbed()
        self.testbed.activate()
        self.testbed.setup_env(app_id='bseu-api', GAE_VERSION='test')

    def tearDown(self):
        self.testbed.deactivate()


class TestAjaxProxy(GAETestCase):

    def _client(self):
        from main import app
        app.config['TESTING'] = True
        return app.test_client()

    @mock.patch('main.bseu_schedule.is_bseu_marked_down', return_value=False)
    @mock.patch('main.requests.post')
    def test_proxy_returns_bseu_down_on_405(self, post, _is_down):
        response = mock.Mock()
        response.ok = False
        response.status_code = 405
        post.return_value = response

        rv = self._client().get(
            f'/proxy?__act={GET_FORMS_ACT}&faculty=14')

        self.assertEqual(rv.status_code, 200)
        self.assertEqual(json.loads(rv.data), {'error': 'bseu_down'})

    @mock.patch('main.bseu_schedule.mark_bseu_down')
    @mock.patch('main.bseu_schedule.is_bseu_marked_down', return_value=False)
    @mock.patch('main.requests.post')
    def test_proxy_marks_bseu_down_on_503(self, post, _is_down, mark_down):
        response = mock.Mock()
        response.ok = False
        response.status_code = 503
        post.return_value = response

        rv = self._client().get(
            f'/proxy?__act={GET_FORMS_ACT}&faculty=14')

        self.assertEqual(rv.status_code, 200)
        self.assertEqual(json.loads(rv.data), {'error': 'bseu_down'})
        mark_down.assert_called_once_with()

    @mock.patch('main.bseu_schedule.is_bseu_marked_down', return_value=False)
    @mock.patch('main.requests.post')
    def test_proxy_rejects_missing_act(self, post, _is_down):
        rv = self._client().get('/proxy?faculty=14')

        self.assertEqual(rv.status_code, 400)
        post.assert_not_called()

    @mock.patch('main.bseu_schedule.is_bseu_marked_down', return_value=False)
    @mock.patch('main.requests.post')
    def test_proxy_allows_get_forms_without_form_or_course(self, post, _is_down):
        response = mock.Mock()
        response.ok = True
        response.content = b'[]'
        post.return_value = response

        rv = self._client().get(f'/proxy?__act={GET_FORMS_ACT}&faculty=534')

        self.assertEqual(rv.status_code, 200)
        post.assert_called_once()

    @mock.patch('main.bseu_schedule.is_bseu_marked_down', return_value=False)
    @mock.patch('main.requests.post')
    def test_proxy_rejects_form_below_min(self, post, _is_down):
        rv = self._client().get(
            f'/proxy?__act={GET_GROUPS_ACT}&faculty=534&form=1&course=4')

        self.assertEqual(rv.status_code, 400)
        post.assert_not_called()

    @mock.patch('main.bseu_schedule.is_bseu_marked_down', return_value=False)
    @mock.patch('main.requests.post')
    def test_proxy_rejects_course_out_of_range(self, post, _is_down):
        for course in ('0', '7'):
            with self.subTest(course=course):
                post.reset_mock()
                rv = self._client().get(
                    f'/proxy?__act={GET_GROUPS_ACT}&faculty=534&form=10&course={course}')

                self.assertEqual(rv.status_code, 400)
                post.assert_not_called()

    @mock.patch('main.bseu_schedule.is_bseu_marked_down', return_value=False)
    @mock.patch('main.requests.post')
    def test_proxy_ignores_extra_query_params(self, post, _is_down):
        response = mock.Mock()
        response.ok = True
        response.content = b'[]'
        post.return_value = response

        rv = self._client().get(
            f'/proxy?__act={GET_GROUPS_ACT}&faculty=534&form=10&course=4'
            '&period=3&group=1')

        self.assertEqual(rv.status_code, 200)
        post.assert_called_once()
        posted_body = post.call_args[1]['data']
        posted = {k: v[0] for k, v in parse_qs(posted_body).items()}
        self.assertEqual(
            set(posted.keys()),
            {'__act', 'faculty', 'form', 'course'},
        )
        self.assertNotIn('period', posted)
        self.assertNotIn('group', posted)

    @mock.patch('main.bseu_schedule.is_bseu_marked_down', return_value=False)
    @mock.patch('main.requests.post')
    def test_proxy_forwards_valid_request(self, post, _is_down):
        response = mock.Mock()
        response.ok = True
        response.content = b'[{"value":"1","text":"A"}]'
        post.return_value = response

        rv = self._client().get(
            f'/proxy?__act={GET_GROUPS_ACT}&faculty=534&form=10&course=4')

        self.assertEqual(rv.status_code, 200)
        post.assert_called_once()

    @mock.patch('main.bseu_schedule.is_bseu_marked_down', return_value=False)
    @mock.patch('main.requests.post')
    def test_proxy_returns_400_on_non_utf8_body(self, post, _is_down):
        response = mock.Mock()
        response.ok = True
        response.content = bytes([0xd0])
        post.return_value = response

        rv = self._client().get(
            f'/proxy?__act={GET_GROUPS_ACT}&faculty=534&form=10&course=4')

        self.assertEqual(rv.status_code, 400)

    def test_robots_txt_disallows_proxy(self):
        robots_path = os.path.join(
            os.path.dirname(__file__), '..', 'static', 'robots.txt')
        with open(robots_path, encoding='utf-8') as robots_file:
            content = robots_file.read()
        self.assertIn('Disallow: /proxy', content)
        self.assertIn('User-agent: Amazonbot', content)
        self.assertNotIn('User-agent: *', content)
