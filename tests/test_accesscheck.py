import unittest
from accesscheck import audit

def rules(body):
    return [f['rule'] for f in audit('<html lang="en"><head><title>Test</title></head><body>'+body+'</body></html>')['findings']]
class TestAudit(unittest.TestCase):
    def test_clean(self): self.assertEqual(rules('<h1>Hello</h1><img alt="" src="x"><label for="e">Email</label><input id="e"><button>Save</button>'),[])
    def test_documents(self): self.assertEqual({f['rule'] for f in audit('<html><body></body></html>')['findings']},{'document-lang','document-title'})
    def test_img(self): self.assertEqual(rules('<img src="x"><img alt="" src="y">'),['image-alt'])
    def test_label(self): self.assertEqual(rules('<input placeholder="Name"><textarea></textarea><select></select>'),['form-label']*3)
    def test_wrapped_label(self): self.assertEqual(rules('<label>Email <input></label>'),[])
    def test_labelledby(self): self.assertEqual(rules('<span id="n" hidden>Name</span><input aria-labelledby="n">'),[])
    def test_missing_ref(self): self.assertEqual(rules('<input aria-labelledby="no">'),['broken-labelledby','form-label'])
    def test_duplicate(self): self.assertEqual(rules('<div id="x"></div><div id="x"></div>'),['duplicate-id']*2)
    def test_hidden(self): self.assertEqual(rules('<div hidden><img><button></button></div><input type="hidden">'),[])
    def test_button_link(self): self.assertEqual(rules('<button><span aria-hidden="true">X</span></button><a href="/x"></a>'),['control-name']*2)
    def test_image_link(self): self.assertEqual(rules('<a href="/x"><img alt="Home" src="x"></a>'),[])
    def test_heading(self): self.assertEqual(rules('<h1>One</h1><h3>Three</h3>'),['heading-order'])
    def test_media(self): self.assertEqual(rules('<iframe></iframe><video></video>'),['iframe-title','video-captions'])
    def test_caption(self): self.assertEqual(rules('<video><track kind="captions"></video>'),[])
    def test_image_input(self): self.assertEqual(rules('<input type="image" src="x">'),['image-input-name'])
    def test_button_input(self): self.assertEqual(rules('<input type="button">'),['control-name'])
    def test_script(self): self.assertEqual(rules('<script>var a="<img>";</script>'),[])
    def test_deep(self): self.assertRaises(ValueError,audit,'<div>'*130)
    def test_line_number(self): self.assertEqual(audit('<html lang="en"><title>T</title>\n<img>')['findings'][0]['line'],2)
    def test_large(self): self.assertRaises(ValueError,audit,'x'*200001)
if __name__=='__main__': unittest.main()
