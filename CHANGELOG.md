# Changelog

## [1.6.2-rc.0](https://github.com/blunderstone/leap/compare/v1.6.1-rc.0...v1.6.2-rc.0) (2026-12-04)


### Bug Fixes

* **check-md:** prevent false positives and destructive --fix edits on digit-leading inline LaTeX math ([#100](https://github.com/blunderstone/leap/issues/100)) ([a7e868d](https://github.com/blunderstone/leap/commit/a7e868d59afb62cfe2dee8a07c38c86ca8038397))

## [1.6.1-rc.0](https://github.com/blunderstone/leap/compare/v1.6.0-rc.0...v1.6.1-rc.0) (2026-12-04)


### Bug Fixes

* **check-md:** prevent false positives and unsafe --fix edits in list-indented fenced code blocks ([#97](https://github.com/blunderstone/leap/issues/97)) ([3823ad7](https://github.com/blunderstone/leap/commit/3823ad7f45625b14e9d918b2233d6d6973bca971))

## [1.6.0-rc.0](https://github.com/blunderstone/leap/compare/v1.5.0-rc.0...v1.6.0-rc.0) (2026-12-04)


### Features

* **check-md:** add MD-DATE-001 ISO 8601 date validation rule and autofix ([#93](https://github.com/blunderstone/leap/issues/93)) ([2d68285](https://github.com/blunderstone/leap/commit/2d682851d0ea6c2416889e3f9a4ba6a2772929dc))
* **check-md:** add MD-MATH-001 lint rule and autofix for unescaped dollar sign math collisions ([#92](https://github.com/blunderstone/leap/issues/92)) ([73ef0ec](https://github.com/blunderstone/leap/commit/73ef0ecbbc281b4b8734314aa2519ed2c0af49f1))
* **skills:** add antigravity cli (agy) skill projection ([#87](https://github.com/blunderstone/leap/issues/87)) ([161501d](https://github.com/blunderstone/leap/commit/161501d597d64a5ed304ade34d42fbfb0b975e44))
* **skills:** leap-dev deliberate refactor review and gating ([#88](https://github.com/blunderstone/leap/issues/88)) ([0046651](https://github.com/blunderstone/leap/commit/0046651cabacda47bc06f455b50ac27fd85695e3))
* **skills:** worktree-aware leap-start ([#85](https://github.com/blunderstone/leap/issues/85)) ([df3e0b2](https://github.com/blunderstone/leap/commit/df3e0b2e697994be467883e5272baad2a6822db7))


### Bug Fixes

* **check-md:** apply .check-md.yml rules and scoring configuration ([#90](https://github.com/blunderstone/leap/issues/90)) ([6bbb389](https://github.com/blunderstone/leap/commit/6bbb3891b91ac23032bcc1ef1a1817a5e3e82bb0))
* **check-md:** handle hard-wrapped list items in Rule 2 ([#89](https://github.com/blunderstone/leap/issues/89)) ([f83f083](https://github.com/blunderstone/leap/commit/f83f08351be61cd474668a8a8c78b613f68bec7e))
* **qmd,setup:** windows/git bash qmd and subdirectory setup fixes ([#94](https://github.com/blunderstone/leap/issues/94)) ([ebf0b96](https://github.com/blunderstone/leap/commit/ebf0b96325ee902d202afa35da6bef7f70715665))
* **qmd:** scheduled refresh macOS TCC fix and health checks ([#95](https://github.com/blunderstone/leap/issues/95)) ([6a02195](https://github.com/blunderstone/leap/commit/6a021951a5e7ecd0ad4a4e07638930fe86e5696d))

## [1.5.0-rc.0](https://github.com/blunderstone/leap/compare/v1.4.1-rc.0...v1.5.0-rc.0) (2026-09-02)


### Features

* **kb:** establish github-native project management structure ([#68](https://github.com/blunderstone/leap/issues/68)) ([0af7831](https://github.com/blunderstone/leap/commit/0af7831229df69e89610128a67b10f7a2865873d))
* **scripts:** support configurable LEAP username ([#72](https://github.com/blunderstone/leap/issues/72)) ([28a94b9](https://github.com/blunderstone/leap/commit/28a94b9badf9c2fa03d1a41a097f9ebab56f91d2))

## [1.4.1-rc.0](https://github.com/blunderstone/leap/compare/v1.4.0-rc.0...v1.4.1-rc.0) (2026-09-01)


### Bug Fixes

* **cli:** resolve pin-leap.sh heredoc corruption and path nesting ([#63](https://github.com/blunderstone/leap/issues/63)) ([50dc8ac](https://github.com/blunderstone/leap/commit/50dc8ac30e6694c28d2b9739927dab0f9a4b566e))
* **cli:** update setup-leap.sh interactive prompt defaults to yes ([#61](https://github.com/blunderstone/leap/issues/61)) ([aa9dfcd](https://github.com/blunderstone/leap/commit/aa9dfcd22c295a9dd04019436fb86d46ba1ced9c))


### Documentation Standards & Guides

* **readme:** integrate official branding and website navigation links ([#66](https://github.com/blunderstone/leap/issues/66)) ([097b16d](https://github.com/blunderstone/leap/commit/097b16dbdeb24c25ebb4cb79f02065cc7fb95148))

## [1.4.0-rc.0](https://github.com/blunderstone/leap/compare/v1.3.0-rc.0...v1.4.0-rc.0) (2026-08-29)


### Features

* **cli:** implement --version CLI option ([#47](https://github.com/blunderstone/leap/issues/47)) ([7f1ff52](https://github.com/blunderstone/leap/commit/7f1ff528988b7c117e0324e9b66bd50b3c69a43e))
* **scripts:** extract shell assert library ([#51](https://github.com/blunderstone/leap/issues/51)) ([568eb81](https://github.com/blunderstone/leap/commit/568eb81e7fd4328a07801f0270f8ac52eedb4a16))
* **scripts:** submodule pinning utility ([#38](https://github.com/blunderstone/leap/issues/38)) ([f47d88e](https://github.com/blunderstone/leap/commit/f47d88ea4f789bf0009fc4d2567b79cfbe118cf7))
* **workflow:** configure release-please for leap documentation & methodology ([#56](https://github.com/blunderstone/leap/issues/56)) ([0454140](https://github.com/blunderstone/leap/commit/0454140630ac287f1de69e95a50ba30809b70a0c))


### Bug Fixes

* **qmd:** prevent qmd-config collision and secure context hints ([#49](https://github.com/blunderstone/leap/issues/49)) ([ab21570](https://github.com/blunderstone/leap/commit/ab21570fdfa2519d474e860cd8475273b195dabc))
* **setup:** setup and qmd configuration fixes ([#54](https://github.com/blunderstone/leap/issues/54)) ([f292f9e](https://github.com/blunderstone/leap/commit/f292f9eeac489581c2eef594acb5df499720f345))
* **setup:** setup script and migration gaps ([#50](https://github.com/blunderstone/leap/issues/50)) ([05b18e9](https://github.com/blunderstone/leap/commit/05b18e9334911c5f4f0050d242d0903b927afb01))


### Documentation Standards & Guides

* **kb:** standardize date formatting ([#42](https://github.com/blunderstone/leap/issues/42)) ([6f1129f](https://github.com/blunderstone/leap/commit/6f1129fbc44e26dd4350eb92ca8e51fc1fe925b4))

## [1.2.0-beta.0](https://github.com/blunderstone/leap/compare/v1.1.0-beta.0...v1.2.0-beta.0) (2026-08-28)


### Features

* **scripts:** submodule pinning utility ([#38](https://github.com/blunderstone/leap/issues/38)) ([f47d88e](https://github.com/blunderstone/leap/commit/f47d88ea4f789bf0009fc4d2567b79cfbe118cf7))

## 1.1.0-beta.0 (2026-08-26)

* Initial public pre-release of the LEAP workspace and check-md linter.
