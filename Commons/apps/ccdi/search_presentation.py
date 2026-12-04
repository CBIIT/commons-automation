"""Responsive search controls, keyboard operation and browser accessibility-tree checks."""

import re

from playwright.sync_api import expect


class CCDISearchPresentation:
    # ---------------------------------------------------------------------------
    # Desktop tabs and the native mobile result-category selector
    # ---------------------------------------------------------------------------

    def select_category(self, tab):
        dropdown = self.page.locator('#global-search-category:visible')
        if dropdown.count():
            options = dropdown.locator('option').evaluate_all('es=>es.map(e=>({value:e.value,text:e.textContent}))')
            matches = [row['value'] for row in options if re.match(rf'^{re.escape(tab)}\b', row['text'])]
            assert len(matches) == 1, f'No unique mobile category for {tab}'
            if dropdown.input_value() != matches[0]:
                dropdown.select_option(matches[0])
            expect(dropdown).to_have_value(matches[0])
            return
        if not getattr(self, '_keyboard_mode', False):
            return super().select_category(tab)
        target = self.page.get_by_role('tab', name=re.compile(rf'^{re.escape(tab)}\b'))
        if target.get_attribute('aria-selected') == 'true':
            return
        tabs = self.page.get_by_role('tab')
        self._tab_to_control(self.page.locator('[role="tab"][tabindex="0"]'))
        for _ in range(tabs.count()):
            if target.evaluate('e=>e===document.activeElement'):
                self.page.keyboard.press('Enter')
                expect(target).to_have_attribute('aria-selected','true')
                return
            self.page.keyboard.press('ArrowRight')
        raise AssertionError(f'Arrow-key navigation could not reach {tab}')

    def _tab_to_control(self, target):
        for _ in range(100):
            if target.evaluate('e=>e===document.activeElement'):
                return
            self.page.keyboard.press('Tab')
        raise AssertionError('The search control cannot be reached through the Tab sequence')

    # ---------------------------------------------------------------------------
    # Mobile, tablet and desktop layout with real search submission
    # ---------------------------------------------------------------------------

    def verify_responsive_search(self):
        previous = self.page.viewport_size
        try:
            for width in (390,768,1920):
                self.page.set_viewport_size({'width':width,'height':900})
                self.app.goto('/')
                self.verify_results('Participants','PBBWYT')
                def layout(evidence):
                    assert self.last_verified, 'The viewport search did not pass'
                    search = self.page.locator(self.CONTROLS.results_input + ':visible')
                    expect(search).to_be_visible()
                    expect(self.panel().get_by_role('heading', name='PBBWYT', exact=True)).to_be_visible()
                    rects = {'input':search.bounding_box(), 'results':self.panel().bounding_box()}
                    evidence['actual'] = {'viewport':width,'bounds':rects}
                    for name,rect in rects.items():
                        assert rect and rect['x'] >= -1 and rect['x'] + rect['width'] <= width + 1, f'{name} extends outside the {width}px viewport: {rect}'
                    if width == 390:
                        expect(self.page.get_by_label('Search result category')).to_be_visible()
                self.record_check(f'Responsive search at {width}px', layout, tab='Participants')
        finally:
            if previous:
                self.page.set_viewport_size(previous)

    # ---------------------------------------------------------------------------
    # Keyboard reachability, submission and screen-reader-facing names/states
    # ---------------------------------------------------------------------------

    def verify_keyboard_search(self):
        self.app.goto('/')
        self._keyboard_mode = True
        try:
            def reach(evidence):
                search = self.page.locator(self.CONTROLS.header_input + ':visible')
                self._tab_to_control(search)
                evidence['actual'] = {'focused_input':search.get_attribute('id')}
            self.record_check('Header search is reachable by Tab', reach)
            self.verify_results('Participants','PBBWYT')
            def selected(evidence):
                tab = self.page.get_by_role('tab',name=re.compile(r'^Participants\b'))
                expect(tab).to_have_attribute('aria-selected','true')
                labelled_by = self.panel().get_attribute('aria-labelledby')
                assert labelled_by == tab.get_attribute('id'), 'Result panel is not labelled by the selected tab'
                evidence['actual'] = {'selected_tab':tab.inner_text(),'panel_label':labelled_by}
            self.record_check('Keyboard-selected tab exposes its panel state', selected)
        finally:
            self._keyboard_mode = False

    def verify_search_accessible_names(self):
        for label,selector in (('Header search',self.CONTROLS.header_input),
                               ('Results search',self.CONTROLS.results_input)):
            def audit(evidence):
                control = self.page.locator(selector + ':visible')
                expect(control).to_have_count(1)
                node = self.page.accessibility.snapshot(root=control.element_handle(), interesting_only=False)
                evidence['actual'] = node
                assert node and node.get('role') in ('searchbox','textbox','combobox'), 'Search input has no exposed input role'
                assert node.get('name','').strip(), f'{label} has no accessible name in the browser accessibility tree'
            self.record_check(f'{label} accessible name', audit)
