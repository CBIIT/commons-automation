"""FAQ content and category verification against the reviewed Markdown."""


from playwright.sync_api import expect

from Commons.apps.ccdi.content_pages import READ_CONTENT
from Commons.apps.ccdi.content_sources import parse_faq_content
from Commons.apps.ccdi.release_notes import normalize_release_text


class FAQContentPages:
    FAQ_LOCATORS = {'items':'.faqItem','question':'.faqQuestionRow','answer':'.faqAnswer',
        'title':'.faqQuestionText'}

    # ---------------------------------------------------------------------------
    # Complete FAQ membership, expandable answers and embedded links
    # ---------------------------------------------------------------------------

    def verify_faq_page_content(self):
        """Read every answer and verify source-defined questions and categories."""
        def compare():
            source=parse_faq_content(self._page_source_text)
            self.goto('faqs')
            items=self.page.locator(self.FAQ_LOCATORS['items'])
            expect(items.first).to_be_visible()
            questions=[normalize_release_text(t) for t in items.locator(self.FAQ_LOCATORS['title']).all_text_contents()]
            self._compare_content_field('FAQs','Question membership',sorted(r['question'] for r in source['records']),sorted(questions))
            observed=[]
            for record in source['records']:
                matches=[index for index,title in enumerate(questions) if title==record['question']]
                assert len(matches)==1,f"Expected one matching question: {record['question']}"
                item=items.nth(matches[0])
                toggle=item.locator(self.FAQ_LOCATORS['question'])
                if toggle.get_attribute('aria-expanded')!='true':
                    toggle.click()
                expect(toggle).to_have_attribute('aria-expanded','true')
                answer=item.locator(self.FAQ_LOCATORS['answer'])
                expect(answer).to_be_visible()
                actual=answer.evaluate(READ_CONTENT,'')
                observed.append({'question':record['question'],**actual})
                self._compare_content_field(record['question'],'Complete answer',record['body'],normalize_release_text(actual['body']))
                self._compare_content_links(record['question'],record['links'],actual['links'])
                toggle.click()
                expect(toggle).to_have_attribute('aria-expanded','false')
                expect(answer).not_to_be_visible()
            self._content_observed['FAQs']=observed
            for category,name in source['categories'].items():
                self.page.get_by_test_id(f'faq-category-{category}').click()
                expect(self.page.get_by_test_id('faq-category-title')).to_have_text(name)
                expected=sorted(r['question'] for r in source['records'] if r['category']==category)
                actual=sorted(normalize_release_text(t) for t in items.locator(self.FAQ_LOCATORS['title']).all_text_contents())
                self._compare_content_field(name,'Category question membership',expected,actual)
                self._compare_content_field(name,'Displayed count',len(expected),int(self.page.get_by_test_id(f'faq-count-{category}').inner_text()))
            self.page.get_by_test_id('faq-category-all').click()
            self._compare_content_field('FAQs','All category reset',len(source['records']),items.count())
        self._run_content_collection('FAQs',compare)
