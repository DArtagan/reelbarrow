# Changelog

## [0.15.0](https://github.com/DArtagan/reelbarrow/compare/v0.14.0...v0.15.0) (2027-01-01)


### ⚠ BREAKING CHANGES

* **analyse:** a video is measured as its properties and its packets, and a DVD image's CRC64 and wholeness with its disc (case schema 5), so the first run measures every file again

### Features

* **analyse:** a Blu-ray backup's absent and short clips are measured, so the first run measures every file again ([d601c32](https://github.com/DArtagan/reelbarrow/commit/d601c32b37fc337f552a7d4fc5114838f325ed4b))
* **analyse:** a video is measured as its properties and its packets, and a DVD image's CRC64 and wholeness with its disc (case schema 5), so the first run measures every file again ([7361d72](https://github.com/DArtagan/reelbarrow/commit/7361d72d05a220daa0f8bcf918e01d103aaaa36e))
* **case:** a case of schema 4 is read through its upgrade, keeping its name ([7361d72](https://github.com/DArtagan/reelbarrow/commit/7361d72d05a220daa0f8bcf918e01d103aaaa36e))
* **choose:** a Blu-ray or DVD image ripped again, whose every copy the library has as good or better, deletes its own copies and files nothing ([ce78914](https://github.com/DArtagan/reelbarrow/commit/ce78914c5b0ada305cd177aab713d88447734a34))
* **choose:** a disc ripped again better replaces the library's transcodes and adds what it lacked, a raw copy the same byte for byte staying ([ce78914](https://github.com/DArtagan/reelbarrow/commit/ce78914c5b0ada305cd177aab713d88447734a34))
* **choose:** a DVD ripped again to an image replaces the MKVs filed of it, where the image holds each, every stream's packets the same ([eddd18d](https://github.com/DArtagan/reelbarrow/commit/eddd18d93642f3dab50e8a0666cc3703243a309a))
* **choose:** a DVD ripped to MKVs alone, whose every copy the library betters, deletes its own copies and files nothing ([7361d72](https://github.com/DArtagan/reelbarrow/commit/7361d72d05a220daa0f8bcf918e01d103aaaa36e))
* **choose:** a failed job whose every copy the library has as good or better deletes its own copies ([d601c32](https://github.com/DArtagan/reelbarrow/commit/d601c32b37fc337f552a7d4fc5114838f325ed4b))
* **choose:** a failed job's raw copy is deleted where the library holds its disc whole ([d601c32](https://github.com/DArtagan/reelbarrow/commit/d601c32b37fc337f552a7d4fc5114838f325ed4b))
* **choose:** two transcodes of one disc title are compared by their tracks, default audio, bit depth, HandBrake version, and date ([7361d72](https://github.com/DArtagan/reelbarrow/commit/7361d72d05a220daa0f8bcf918e01d103aaaa36e))
* **executor:** a file is deleted only at the size and time it was listed with, and a sidecar already there is written again ([ce78914](https://github.com/DArtagan/reelbarrow/commit/ce78914c5b0ada305cd177aab713d88447734a34))


### Bug Fixes

* **nothing-left:** an empty folder changed since a failed job finished is left, as a later job's ([d601c32](https://github.com/DArtagan/reelbarrow/commit/d601c32b37fc337f552a7d4fc5114838f325ed4b))


### Documentation

* **todos:** library-reconciliation drops entries from before reelbarrow, which library-conformance takes ([87f30c0](https://github.com/DArtagan/reelbarrow/commit/87f30c0905c4a403331fb45820b7cebfc0a20758))
* **todos:** second-disc spec, and library-reconciliation's last two tiers as measured ([49eb72f](https://github.com/DArtagan/reelbarrow/commit/49eb72f838c17353455db79f952cf10f1e5ba80d))

## [0.14.0](https://github.com/DArtagan/reelbarrow/compare/v0.13.0...v0.14.0) (2026-12-30)


### ⚠ BREAKING CHANGES

* **analyse:** each stream of a transcode is hashed with SHA-256, in place of its video's MD5, and SHA-256 is reelbarrow's one hash but TheDiscDB's
* **library:** the library is asked one question of a film, what it holds of it, every folder holding it listed (case schema 4)

### Features

* **analyse:** each stream of a transcode is hashed with SHA-256, in place of its video's MD5, and SHA-256 is reelbarrow's one hash but TheDiscDB's ([ffdd90b](https://github.com/DArtagan/reelbarrow/commit/ffdd90be58b822ac0044878a5af54b510f47722b))
* **case:** a case of schema 3 is read through its upgrade, its filings kept ([ffdd90b](https://github.com/DArtagan/reelbarrow/commit/ffdd90be58b822ac0044878a5af54b510f47722b))
* **choose:** a re-rip whose every copy the library holds, the same file, deletes its own copies and files nothing ([c2527d1](https://github.com/DArtagan/reelbarrow/commit/c2527d1e48fd2a8f669f89d15ac9a92fbf9433f3))
* **executor:** a library changed since planning names every path the plan touches, and counts the rest ([ffdd90b](https://github.com/DArtagan/reelbarrow/commit/ffdd90be58b822ac0044878a5af54b510f47722b))
* **executor:** a plan that only deletes outside the library keeps its case in the case folder ([c2527d1](https://github.com/DArtagan/reelbarrow/commit/c2527d1e48fd2a8f669f89d15ac9a92fbf9433f3))
* **library:** the library is asked one question of a film, what it holds of it, every folder holding it listed (case schema 4) ([ffdd90b](https://github.com/DArtagan/reelbarrow/commit/ffdd90be58b822ac0044878a5af54b510f47722b))


### Documentation

* **todos:** kinds-declare-behaviour spec ([ffdd90b](https://github.com/DArtagan/reelbarrow/commit/ffdd90be58b822ac0044878a5af54b510f47722b))
* **todos:** retire dvd-images spec ([#86](https://github.com/DArtagan/reelbarrow/issues/86)) ([2f5f371](https://github.com/DArtagan/reelbarrow/commit/2f5f3715394fc330a6314b66a5efacc278635875))
* **todos:** retire fingerprints spec ([#85](https://github.com/DArtagan/reelbarrow/issues/85)) ([5ee8ac2](https://github.com/DArtagan/reelbarrow/commit/5ee8ac2b6fc0d702f59365a71c3b056e5f2350ab))

## [0.13.0](https://github.com/DArtagan/reelbarrow/compare/v0.12.0...v0.13.0) (2026-12-22)


### Features

* **case:** a case of schema 1 is read through its upgrades, keeping its name ([#82](https://github.com/DArtagan/reelbarrow/issues/82)) ([3e6090b](https://github.com/DArtagan/reelbarrow/commit/3e6090b666212174901134c45b4fd67417aab6c7))
* **classify:** a title as long as a film is an extra only by its audio and its label ([#77](https://github.com/DArtagan/reelbarrow/issues/77)) ([1781ea0](https://github.com/DArtagan/reelbarrow/commit/1781ea07414f1c53d14e1f6858ccd33dbfa9f046))


### Bug Fixes

* **intake:** a name the share won't stat is read from its parent's listing ([#80](https://github.com/DArtagan/reelbarrow/issues/80)) ([f0d7daf](https://github.com/DArtagan/reelbarrow/commit/f0d7daf9f45ea05983eb08c16b4ce67f9970eb40))


### Documentation

* **todos:** library-reconciliation worked in tiers, the library measured and never read for its records ([#81](https://github.com/DArtagan/reelbarrow/issues/81)) ([0fb1e6d](https://github.com/DArtagan/reelbarrow/commit/0fb1e6d98a0d21121b4917d0dd563f764472bc37))
* **todos:** retire plan-cache spec ([#78](https://github.com/DArtagan/reelbarrow/issues/78)) ([f2095cb](https://github.com/DArtagan/reelbarrow/commit/f2095cb3f6554be06da516c6c95dc3a928b93d8d))

## [0.12.0](https://github.com/DArtagan/reelbarrow/compare/v0.11.0...v0.12.0) (2026-12-20)


### ⚠ BREAKING CHANGES

* **case:** measurements are needs, answered from the unit's earlier cases where its file is unchanged, so a run straight after another reads no media (case schema 3; schema 2 cases are still read, and keep their names)

### Features

* **case:** measurements are needs, answered from the unit's earlier cases where its file is unchanged, so a run straight after another reads no media (case schema 3; schema 2 cases are still read, and keep their names) ([f12fa8c](https://github.com/DArtagan/reelbarrow/commit/f12fa8c903be9576ced2735cd414572c30120aa1))
* **case:** the case's schema types every answer, in the form its need reads ([f12fa8c](https://github.com/DArtagan/reelbarrow/commit/f12fa8c903be9576ced2735cd414572c30120aa1))
* **cli:** plan and file say what each plan measured and why, and the run's total; a run that read nothing says nothing of measuring ([f12fa8c](https://github.com/DArtagan/reelbarrow/commit/f12fa8c903be9576ced2735cd414572c30120aa1))
* **executor:** the check before filing measures again every measurement taken from an earlier case, and stops as basis_changed where one differs ([f12fa8c](https://github.com/DArtagan/reelbarrow/commit/f12fa8c903be9576ced2735cd414572c30120aa1))
* plan a DVD ripped to an image, and file it as the image and disc.json ([#75](https://github.com/DArtagan/reelbarrow/issues/75)) ([d82f0b2](https://github.com/DArtagan/reelbarrow/commit/d82f0b23548d8e35320750d33ce1b0785748de0a))


### Bug Fixes

* **plan:** a later job's files in a filed unit's folder leave it filed ([#71](https://github.com/DArtagan/reelbarrow/issues/71)) ([3b0dfc1](https://github.com/DArtagan/reelbarrow/commit/3b0dfc14b8d84bc88fcdcd14dc01cd4ee82afb37))


### Documentation

* **agents:** a merged pull request's worktree and branch are removed, its captures saved first ([#74](https://github.com/DArtagan/reelbarrow/issues/74)) ([e1d7704](https://github.com/DArtagan/reelbarrow/commit/e1d7704ee7134655ba070759204dbe4a0b1d74a7))
* **design:** when a measurement is reused, and the two pod runs that measured the time it saves ([f12fa8c](https://github.com/DArtagan/reelbarrow/commit/f12fa8c903be9576ced2735cd414572c30120aa1))
* **todos:** retire going-live spec ([#70](https://github.com/DArtagan/reelbarrow/issues/70)) ([8e95910](https://github.com/DArtagan/reelbarrow/commit/8e95910e5302d2bfc6e1fa8063e216f77a7dd794))

## [0.11.0](https://github.com/DArtagan/reelbarrow/compare/v0.10.1...v0.11.0) (2026-12-16)


### ⚠ BREAKING CHANGES

* **image:** the image runs reelbarrow file, once, and exits
* remove serve, the web UI, and REELBARROW_DATA_DIR
* **case:** a case holds its evidence whole, every answer recorded once by its need, and its plan as the decision alone (case schema 2; schema 1 cases are no longer read)
* **plan:** the planner asks nothing: every question is a need, answered by the gatherer in a loop that stops on its own

### Features

* **case:** a case holds its evidence whole, every answer recorded once by its need, and its plan as the decision alone (case schema 2; schema 1 cases are no longer read) ([8e1a788](https://github.com/DArtagan/reelbarrow/commit/8e1a7888ec45fc22601347f3bd3f58deac0f833b))
* **executor:** every recorded answer is asked again before filing, and a source that can't be asked stops it as not_checked ([8e1a788](https://github.com/DArtagan/reelbarrow/commit/8e1a7888ec45fc22601347f3bd3f58deac0f833b))
* **image:** the image runs reelbarrow file, once, and exits ([86c5f4a](https://github.com/DArtagan/reelbarrow/commit/86c5f4ae6b2647ed5b9ec0507cc9ab2102960ebf))
* **plan:** a filed unit stays filed however its manifest changes since, the change noted in its check ([86c5f4a](https://github.com/DArtagan/reelbarrow/commit/86c5f4ae6b2647ed5b9ec0507cc9ab2102960ebf))
* **plan:** a manifest with nothing left on the share plans nothing left, filed or gone, by the case folder's record ([86c5f4a](https://github.com/DArtagan/reelbarrow/commit/86c5f4ae6b2647ed5b9ec0507cc9ab2102960ebf))
* **plan:** the planner asks nothing: every question is a need, answered by the gatherer in a loop that stops on its own ([8e1a788](https://github.com/DArtagan/reelbarrow/commit/8e1a7888ec45fc22601347f3bd3f58deac0f833b))
* remove serve, the web UI, and REELBARROW_DATA_DIR ([86c5f4a](https://github.com/DArtagan/reelbarrow/commit/86c5f4ae6b2647ed5b9ec0507cc9ab2102960ebf))
* **replay:** replay reports each answer it inferred and each recorded one no longer asked ([8e1a788](https://github.com/DArtagan/reelbarrow/commit/8e1a7888ec45fc22601347f3bd3f58deac0f833b))
* **tmdb:** TMDB's and TheDiscDB's replies are kept for the run, so each request is asked once ([8e1a788](https://github.com/DArtagan/reelbarrow/commit/8e1a7888ec45fc22601347f3bd3f58deac0f833b))


### Bug Fixes

* **case_dir:** a case not carried out is written again when today's code plans its evidence otherwise ([8e1a788](https://github.com/DArtagan/reelbarrow/commit/8e1a7888ec45fc22601347f3bd3f58deac0f833b))
* **case:** a case's version names the code that planned it, a release or the release and its commit ([8e1a788](https://github.com/DArtagan/reelbarrow/commit/8e1a7888ec45fc22601347f3bd3f58deac0f833b))


### Documentation

* **todos:** planner-needs spec, its review decided, and every answer once as its second phase ([55052b3](https://github.com/DArtagan/reelbarrow/commit/55052b33b4ca7e6316d525fbb8a1b39983429aed))
* **todos:** prose-clarity splits the design from its evidence, and docs leave Will's quotes to specs ([#63](https://github.com/DArtagan/reelbarrow/issues/63)) ([68fef34](https://github.com/DArtagan/reelbarrow/commit/68fef34860b495c7d62c7c546867ab4308168f27))
* **todos:** reelbarrow stays a command on a schedule, and the roadmap is reordered for throughput ([#65](https://github.com/DArtagan/reelbarrow/issues/65)) ([db4c39c](https://github.com/DArtagan/reelbarrow/commit/db4c39cd697cd2d7ae9c187d5e48f4454d53db65))
* **todos:** retire manifest-loop spec ([#62](https://github.com/DArtagan/reelbarrow/issues/62)) ([73efff9](https://github.com/DArtagan/reelbarrow/commit/73efff95a494fa3af60cea920a0872bfc4256cb5))
* **todos:** retire planner-needs spec ([8e1a788](https://github.com/DArtagan/reelbarrow/commit/8e1a7888ec45fc22601347f3bd3f58deac0f833b))
* **usage:** a branch's code runs in a one-off pod from the CronJob's template ([86c5f4a](https://github.com/DArtagan/reelbarrow/commit/86c5f4ae6b2647ed5b9ec0507cc9ab2102960ebf))

## [0.10.1](https://github.com/DArtagan/reelbarrow/compare/v0.10.0...v0.10.1) (2026-12-14)


### Bug Fixes

* **plan:** send a plan to review when the share won't say whether a recorded folder is there ([260746b](https://github.com/DArtagan/reelbarrow/commit/260746b6188a0785e79e26da841fb00a42860b3b))


### Documentation

* **todos:** retire replay spec ([260746b](https://github.com/DArtagan/reelbarrow/commit/260746b6188a0785e79e26da841fb00a42860b3b))

## [0.10.0](https://github.com/DArtagan/reelbarrow/compare/v0.9.0...v0.10.0) (2026-12-14)


### Features

* **analyse:** record a transcode's video stream's own length ([b6f25cc](https://github.com/DArtagan/reelbarrow/commit/b6f25cc1ca3623ba01af8d4bd470ca880c1234a6))
* checks and steps name their path, and the library answers which folders hold the film ([#54](https://github.com/DArtagan/reelbarrow/issues/54)) ([7937c08](https://github.com/DArtagan/reelbarrow/commit/7937c085087d2fa4f387c7363b0b0093f86c332f))
* **executor:** a case keeps the planner's replies apart from those the sidecars ask while filing, and readers ignore fields they don't know ([da74678](https://github.com/DArtagan/reelbarrow/commit/da74678ce470e549389c01b02baac28960bbf7ba))
* **executor:** a case, reelbarrow-&lt;hash&gt;.json in the film's folder, replaces the filing record: what the planner was given, its plan, and what carrying the plan out did ([da74678](https://github.com/DArtagan/reelbarrow/commit/da74678ce470e549389c01b02baac28960bbf7ba))
* **executor:** a case's name is the first 60 bits of the SHA-256 of its evidence, in lowercase base32, so planning the same evidence again names the same file ([da74678](https://github.com/DArtagan/reelbarrow/commit/da74678ce470e549389c01b02baac28960bbf7ba))
* **plan:** file a Blu-ray backup whose record was written afterwards, its sizes passed and its hash check's result not kept ([b6f25cc](https://github.com/DArtagan/reelbarrow/commit/b6f25cc1ca3623ba01af8d4bd470ca880c1234a6))
* **plan:** pair a Blu-ray transcode by its video stream's length, not its file's ([b6f25cc](https://github.com/DArtagan/reelbarrow/commit/b6f25cc1ca3623ba01af8d4bd470ca880c1234a6))
* **plan:** rule out wholes and parts where no two transcoded playlists play the same clip ([b6f25cc](https://github.com/DArtagan/reelbarrow/commit/b6f25cc1ca3623ba01af8d4bd470ca880c1234a6))
* **plan:** TheDiscDB's reply leaves the plan's basis for the case, and the plan no longer names where its record goes ([da74678](https://github.com/DArtagan/reelbarrow/commit/da74678ce470e549389c01b02baac28960bbf7ba))
* REELBARROW_CASE_DIR keeps a case for every plan made ([#58](https://github.com/DArtagan/reelbarrow/issues/58)) ([6be340d](https://github.com/DArtagan/reelbarrow/commit/6be340df30581e653535579ca42e9cc301f37ed4))
* **replay:** reelbarrow replay plans cases again from their recorded inputs alone, and reports what changed against each case's recorded plan or a baseline run ([be68d42](https://github.com/DArtagan/reelbarrow/commit/be68d42e00f78189a48c30f2422b83c3fabfd798))
* **replay:** replay --export writes a case as a test fixture, outside the video root ([be68d42](https://github.com/DArtagan/reelbarrow/commit/be68d42e00f78189a48c30f2422b83c3fabfd798))
* **scripts:** scripts/replay-baseline replays a corpus on the code at a commit, for a branch to be compared with ([be68d42](https://github.com/DArtagan/reelbarrow/commit/be68d42e00f78189a48c30f2422b83c3fabfd798))


### Documentation

* **agents:** title a spec's retirement docs(todos): retire &lt;slug&gt; spec ([#55](https://github.com/DArtagan/reelbarrow/issues/55)) ([d5b2000](https://github.com/DArtagan/reelbarrow/commit/d5b2000668f02aed33016eaf8fe07e8aa81460bf))
* **design:** backups recorded afterwards, pairing by the video's length, the overlap check, and E59 ([b6f25cc](https://github.com/DArtagan/reelbarrow/commit/b6f25cc1ca3623ba01af8d4bd470ca880c1234a6))
* **design:** the kinds of ingest the design tells apart are situations, and one schema rule covers every document ([da74678](https://github.com/DArtagan/reelbarrow/commit/da74678ce470e549389c01b02baac28960bbf7ba))
* **replay:** docs/replay.md describes replay, and how a corpus is captured, a baseline made, and a change measured ([be68d42](https://github.com/DArtagan/reelbarrow/commit/be68d42e00f78189a48c30f2422b83c3fabfd798))
* say how TheDiscDB is reached, and keep the extras spec's last measured figures ([#57](https://github.com/DArtagan/reelbarrow/issues/57)) ([57e0542](https://github.com/DArtagan/reelbarrow/commit/57e05421b5ecaad77bdef85c1de783cd6c064b6a))
* **todos:** replay rewritten as agreed, with the case and REELBARROW_CASE_DIR ([2c0b1aa](https://github.com/DArtagan/reelbarrow/commit/2c0b1aa7d5c5cc9ab04903c3e3ed070db63f7bb1))
* **todos:** replay, planning recorded cases again, and the pinned pre-filing snapshot ([#50](https://github.com/DArtagan/reelbarrow/issues/50)) ([d80f16e](https://github.com/DArtagan/reelbarrow/commit/d80f16e5e28a83582d8c4f2d26b19b642bb69efe))
* **todos:** retire extras spec ([aea48e1](https://github.com/DArtagan/reelbarrow/commit/aea48e1739d9677aa89558cdda1d9c93d065cc99))

## [0.9.0](https://github.com/DArtagan/reelbarrow/compare/v0.8.0...v0.9.0) (2026-12-11)


### Features

* a failed job's empty folders planned as leftovers ([#48](https://github.com/DArtagan/reelbarrow/issues/48)) ([19dd9d2](https://github.com/DArtagan/reelbarrow/commit/19dd9d280c202222705de7939f9508308bc0c708))
* **analyse:** record a Blu-ray backup's playlists, whether each play item plays its clip whole, and a transcode's video MD5 ([55d892f](https://github.com/DArtagan/reelbarrow/commit/55d892f91569668753771f231a8225d7086b4566))
* **cli:** ask TheDiscDB before planning, its reply kept in the plan's basis and the filing record ([55d892f](https://github.com/DArtagan/reelbarrow/commit/55d892f91569668753771f231a8225d7086b4566))
* **manifest:** record a title ARM skipped as short and unlabelled on a disc TheDiscDB knows ([55d892f](https://github.com/DArtagan/reelbarrow/commit/55d892f91569668753771f231a8225d7086b4566))
* **plan:** corroborate every role against its TheDiscDB label, both ways ([55d892f](https://github.com/DArtagan/reelbarrow/commit/55d892f91569668753771f231a8225d7086b4566))
* **plan:** file a Blu-ray backup whole into its disc's folder, deleting its superseded arm-job.json ([55d892f](https://github.com/DArtagan/reelbarrow/commit/55d892f91569668753771f231a8225d7086b4566))
* **plan:** file a film's extras, named by their TheDiscDB labels or by the fallback ([55d892f](https://github.com/DArtagan/reelbarrow/commit/55d892f91569668753771f231a8225d7086b4566))
* **plan:** pair each transcode with its disc title, a Blu-ray's by its playlist and HandBrake's predicted length ([55d892f](https://github.com/DArtagan/reelbarrow/commit/55d892f91569668753771f231a8225d7086b4566))
* **plan:** rule out a duplicate by its video MD5, and review titles whose wholes and parts weren't compared ([55d892f](https://github.com/DArtagan/reelbarrow/commit/55d892f91569668753771f231a8225d7086b4566))


### Documentation

* AGENTS.md's rules for commas and lists, and the prose-clarity spec ([55d892f](https://github.com/DArtagan/reelbarrow/commit/55d892f91569668753771f231a8225d7086b4566))
* **design:** extras, corroborate and name as stages, and E56–E58 ([55d892f](https://github.com/DArtagan/reelbarrow/commit/55d892f91569668753771f231a8225d7086b4566))
* **todos:** manifest-loop as six pull requests, extras from Downton Abbey and The Great Race ([#45](https://github.com/DArtagan/reelbarrow/issues/45)) ([2f5cb7e](https://github.com/DArtagan/reelbarrow/commit/2f5cb7e0b27aa73134b6cacaa6651c29be2517b5))
* **todos:** mutation-testing, a standing regime and the backlog its first runs found ([#43](https://github.com/DArtagan/reelbarrow/issues/43)) ([835f786](https://github.com/DArtagan/reelbarrow/commit/835f786ef97022ba366854165ea69474c83239d0))

## [0.8.0](https://github.com/DArtagan/reelbarrow/compare/v0.7.1...v0.8.0) (2026-12-07)


### Features

* **analysis:** compute TheDiscDB's content hash for a raw disc copy, recorded by `reelbarrow analyse` ([cb0a148](https://github.com/DArtagan/reelbarrow/commit/cb0a1485b522fc451d27a0ac47b7d93278951e4b))
* **extras:** name a disc's extras from their TheDiscDB labels, or by the volume label and the disc title's number ([cb0a148](https://github.com/DArtagan/reelbarrow/commit/cb0a1485b522fc451d27a0ac47b7d93278951e4b))
* **manifest:** carry TheDiscDB's content hash in a manifest's disc and in disc.json ([cb0a148](https://github.com/DArtagan/reelbarrow/commit/cb0a1485b522fc451d27a0ac47b7d93278951e4b))
* **plan:** name a disc's raw folder `<label> {dvd-<crc64>}`, braces rather than square brackets, which globbing reads as a character class ([8b1de10](https://github.com/DArtagan/reelbarrow/commit/8b1de106518ad1f32b4bbc8514f97aaf0bc5b9db))
* **plan:** name a disc's raw folder by TheDiscDB's content hash, and write raw/'s ignore markers before anything moves in ([cb0a148](https://github.com/DArtagan/reelbarrow/commit/cb0a1485b522fc451d27a0ac47b7d93278951e4b))


### Documentation

* **design:** the planner's structure, and a glossary naming each term's source ([#41](https://github.com/DArtagan/reelbarrow/issues/41)) ([9f7ff80](https://github.com/DArtagan/reelbarrow/commit/9f7ff8001a0c53297afc3a2e2e05fa75e015c3a4))
* **design:** TheDiscDB's content hash as the disc's identity, and how extras are named and filed for Plex and Jellyfin ([cb0a148](https://github.com/DArtagan/reelbarrow/commit/cb0a1485b522fc451d27a0ac47b7d93278951e4b))
* **releasing:** say GitHub wraps the description, so a bare type isn't safe ([#39](https://github.com/DArtagan/reelbarrow/issues/39)) ([53455bf](https://github.com/DArtagan/reelbarrow/commit/53455bf6db3c2ccdbf41b22f2485c1703e87e9e6))
* **releasing:** squash with the pull request's description as the body ([#38](https://github.com/DArtagan/reelbarrow/issues/38)) ([707d119](https://github.com/DArtagan/reelbarrow/commit/707d1198cb97bef733e595c30ccbcc1f41ddaf29))
* retire first-filing ([8b1de10](https://github.com/DArtagan/reelbarrow/commit/8b1de106518ad1f32b4bbc8514f97aaf0bc5b9db))

## [0.7.1](https://github.com/DArtagan/reelbarrow/compare/v0.7.0...v0.7.1) (2026-11-30)


### Bug Fixes

* **analyse:** count a subtitle track with no packets as no events, rather than stop `reelbarrow plan` ([0705ea4](https://github.com/DArtagan/reelbarrow/commit/0705ea4ad06c0223e7ab874f8344e79cf87b1db1))
* **plan:** send a DVD without its CRC64 to review, rather than stop `reelbarrow plan` ([0705ea4](https://github.com/DArtagan/reelbarrow/commit/0705ea4ad06c0223e7ab874f8344e79cf87b1db1))


### Documentation

* **design:** note Shrek's forced subtitle is blank, and Totoro's isn't ([#33](https://github.com/DArtagan/reelbarrow/issues/33)) ([f6cdb34](https://github.com/DArtagan/reelbarrow/commit/f6cdb347db22a42c78ae0b335be1377676ffcb30))
* **design:** record that Plex keeps watched state across a folder rename, once both folders are scanned (E48) ([0705ea4](https://github.com/DArtagan/reelbarrow/commit/0705ea4ad06c0223e7ab874f8344e79cf87b1db1))
* retire subtitle-flags todo spec ([813a68a](https://github.com/DArtagan/reelbarrow/commit/813a68a09007f56357857b835a1a320ca37ecae7))
* **todos:** list the partial Blu-ray raw copies superseded-sources must catch ([#34](https://github.com/DArtagan/reelbarrow/issues/34)) ([da2b5f4](https://github.com/DArtagan/reelbarrow/commit/da2b5f45565a90f751aff09e4374d1f4969241a6))

## [0.7.0](https://github.com/DArtagan/reelbarrow/compare/v0.6.0...v0.7.0) (2026-11-16)


### Features

* **plan:** stop a full subtitle track being forced ([#30](https://github.com/DArtagan/reelbarrow/issues/30)) ([138ad20](https://github.com/DArtagan/reelbarrow/commit/138ad20881ce9f2169149b347cb8ab722d851e7d))


### Documentation

* retire embedded-tags todo spec ([#28](https://github.com/DArtagan/reelbarrow/issues/28)) ([dd1d597](https://github.com/DArtagan/reelbarrow/commit/dd1d5978a4ac2665d93469431103b9bf123ff661))

## [0.6.0](https://github.com/DArtagan/reelbarrow/compare/v0.5.0...v0.6.0) (2026-11-16)


### Features

* **executor:** tag each filed feature with its identity ([#27](https://github.com/DArtagan/reelbarrow/issues/27)) ([14d8f14](https://github.com/DArtagan/reelbarrow/commit/14d8f147857aa4a3565e042356b2a31c9129cab1))


### Documentation

* **agents:** quieten direnv, and run wt switch with --yes ([41eb1dd](https://github.com/DArtagan/reelbarrow/commit/41eb1ddb03fc10916b8fe7d0e64cbd1922aadc9e))
* **executor:** give the filing record a JSON Schema, docs/filing.schema.json ([41eb1dd](https://github.com/DArtagan/reelbarrow/commit/41eb1ddb03fc10916b8fe7d0e64cbd1922aadc9e))
* retire executor ([#24](https://github.com/DArtagan/reelbarrow/issues/24)) ([ae5cc94](https://github.com/DArtagan/reelbarrow/commit/ae5cc94e416bfdab52d3636079f64191e55167ad))
* **todos:** a spec shows an example of each new thing it writes ([41eb1dd](https://github.com/DArtagan/reelbarrow/commit/41eb1ddb03fc10916b8fe7d0e64cbd1922aadc9e))

## [0.5.0](https://github.com/DArtagan/reelbarrow/compare/v0.4.0...v0.5.0) (2026-11-11)


### Features

* **cli:** `reelbarrow file` files each automatic plan, and leaves review and hold plans alone ([5838560](https://github.com/DArtagan/reelbarrow/commit/5838560b64b8fc8cbd4d6fed7b054a988e4fe477))
* **disc-record:** file disc.json as the manifest as filed, with docs/disc.schema.json ([5838560](https://github.com/DArtagan/reelbarrow/commit/5838560b64b8fc8cbd4d6fed7b054a988e4fe477))
* **executor:** carry out automatic plans through one Writer, which refuses every change while dry run is on ([5838560](https://github.com/DArtagan/reelbarrow/commit/5838560b64b8fc8cbd4d6fed7b054a988e4fe477))
* **executor:** keep each filing's record beside disc.json, holding the case it was planned from ([5838560](https://github.com/DArtagan/reelbarrow/commit/5838560b64b8fc8cbd4d6fed7b054a988e4fe477))
* **plex:** ask Plex to scan each filed film's folder ([5838560](https://github.com/DArtagan/reelbarrow/commit/5838560b64b8fc8cbd4d6fed7b054a988e4fe477))
* **sidecars:** write movie.nfo from TMDB, and artwork from TMDB and fanart.tv ([5838560](https://github.com/DArtagan/reelbarrow/commit/5838560b64b8fc8cbd4d6fed7b054a988e4fe477))


### Documentation

* agent notes from single-manifest-plan, and no CLAUDE.local.md ([#21](https://github.com/DArtagan/reelbarrow/issues/21)) ([273c435](https://github.com/DArtagan/reelbarrow/commit/273c43593b1f96871e466406c355b5398847c664))
* **releasing:** list several changelog notes from one squash ([b02cd08](https://github.com/DArtagan/reelbarrow/commit/b02cd089c87084eb70e60a680daf8c1c75024d00))
* **releasing:** the commit-override marker is only ever the block ([baad413](https://github.com/DArtagan/reelbarrow/commit/baad413bf20ccb5634db116408986e375088f2f4))
* retire single-manifest-plan ([#19](https://github.com/DArtagan/reelbarrow/issues/19)) ([e815480](https://github.com/DArtagan/reelbarrow/commit/e815480cdc108710414d1e195167542fe963d2c1))
* **todos:** the embedded-tags and extras specs, ahead of first-filing and manifest-loop ([5838560](https://github.com/DArtagan/reelbarrow/commit/5838560b64b8fc8cbd4d6fed7b054a988e4fe477))

## [0.4.0](https://github.com/DArtagan/reelbarrow/compare/v0.3.1...v0.4.0) (2026-11-10)


### Features

* **plan:** plan and gate one manifest, executing nothing ([#18](https://github.com/DArtagan/reelbarrow/issues/18)) ([16c53e2](https://github.com/DArtagan/reelbarrow/commit/16c53e2ae8dfa67d5aeb00fdcbe14ea531ee4d9a))


### Documentation

* **exporter:** record the exporter proven on the cluster and a real disc ([#17](https://github.com/DArtagan/reelbarrow/issues/17)) ([323ff37](https://github.com/DArtagan/reelbarrow/commit/323ff37a82be68e0fbe40c486265abf2cd68f0ef))
* **todos:** build the pipeline from the smallest loop outward ([#15](https://github.com/DArtagan/reelbarrow/issues/15)) ([a43353d](https://github.com/DArtagan/reelbarrow/commit/a43353dff515ea952f7bd54598e006994ec9d957))

## [0.3.1](https://github.com/DArtagan/reelbarrow/compare/v0.3.0...v0.3.1) (2026-11-09)


### Bug Fixes

* **exporter:** export the jobs the sidecar's first pass skipped ([#14](https://github.com/DArtagan/reelbarrow/issues/14)) ([2897b40](https://github.com/DArtagan/reelbarrow/commit/2897b40bfd5834afd720b17fe4d92f568184e0a6))


### Documentation

* **todos:** fold the fixtures capture into dry-run-planner ([da2c90e](https://github.com/DArtagan/reelbarrow/commit/da2c90ed71ea97fb171f6a0a47ccf8c9fb5282af))

## [0.3.0](https://github.com/DArtagan/reelbarrow/compare/v0.2.0...v0.3.0) (2026-11-09)


### Features

* **analysis:** measure files and raw disc copies ([#5](https://github.com/DArtagan/reelbarrow/issues/5)) ([67ed9e6](https://github.com/DArtagan/reelbarrow/commit/67ed9e669611759574c809eea04ce34cf751d373))
* **exporter:** export ARM's jobs as manifests in reelbarrow's vocabulary ([#12](https://github.com/DArtagan/reelbarrow/issues/12)) ([eb91b70](https://github.com/DArtagan/reelbarrow/commit/eb91b70af01369f5516ae97afc1b19948499cf32))


### Documentation

* **design:** name the stamp's fields for their numbering ([a9a3dac](https://github.com/DArtagan/reelbarrow/commit/a9a3dac17387049f6c8c79d81af60fcb3008096b))
* **design:** name the stamp's title map by its field, `extracted` ([bb867c8](https://github.com/DArtagan/reelbarrow/commit/bb867c8a5e603f5a9c8e996dfed9047de007c6df))
* **design:** pair raw folders by the deployment's job stamp ([df3fb71](https://github.com/DArtagan/reelbarrow/commit/df3fb71ae98fef3d89f7a227349952c3a8797a24))
* **design:** pair raw folders by the deployment's job stamp ([b418158](https://github.com/DArtagan/reelbarrow/commit/b4181583583db1332d9b7b2eebb74bb7228b4532))
* **design:** read the stamp's duplicates and ARM's unrenamed feature ([c8e745d](https://github.com/DArtagan/reelbarrow/commit/c8e745daeed1d0fbf1fb9dbb20ea812a49060116))
* **design:** state the stamp's evolution rule and what `ripped` means ([62a20ce](https://github.com/DArtagan/reelbarrow/commit/62a20cecc8a13fd758467b57dbb8518c1eece918))
* fix references left by the AGENTS.md rename and the stamp field ([ad5da0f](https://github.com/DArtagan/reelbarrow/commit/ad5da0ffb07fde252b3055750b9b141b11dd38c5))
* let a pull request's title decide how it is merged ([#10](https://github.com/DArtagan/reelbarrow/issues/10)) ([6486a47](https://github.com/DArtagan/reelbarrow/commit/6486a4783073f1f2b1a5e7ab9a4bbef8ac134033))
* point references to CLAUDE.md at AGENTS.md ([643f622](https://github.com/DArtagan/reelbarrow/commit/643f622f0195f9f57af431728af60061a28aab51))
* **todos:** export ARM's manifests by polling its database ([#11](https://github.com/DArtagan/reelbarrow/issues/11)) ([5af4d12](https://github.com/DArtagan/reelbarrow/commit/5af4d121f870d08cb4584fe9079635060fb5eea1))

## [0.2.0](https://github.com/DArtagan/reelbarrow/compare/v0.1.1...v0.2.0) (2026-10-20)


### Features

* example compose deployment, generic docs, ARM hook spec ([3e9820c](https://github.com/DArtagan/reelbarrow/commit/3e9820c3c7ac973a1d3a18bf8fde0a5261468f05))
* ship an example compose.yaml ([f8d7c8d](https://github.com/DArtagan/reelbarrow/commit/f8d7c8d4da2aeaf5c689dbe482f83bc4cd391472))


### Bug Fixes

* create /data in the image, owned by the runtime user ([e212319](https://github.com/DArtagan/reelbarrow/commit/e212319449930bd00539d58763c3e4da7f07cc81))


### Documentation

* drop the cluster's internal hostnames ([dfcf5d0](https://github.com/DArtagan/reelbarrow/commit/dfcf5d0e7a077146dccb39e060c060b72cd2c2b2))
* refer to the deployment repository generically ([69459c0](https://github.com/DArtagan/reelbarrow/commit/69459c08da329c2bbec7598d6d161a8454bf705f))

## [0.1.1](https://github.com/DArtagan/reelbarrow/compare/v0.1.0...v0.1.1) (2026-10-19)


### Documentation

* name release tags as release-please writes them ([eb4c5e0](https://github.com/DArtagan/reelbarrow/commit/eb4c5e05654997e5b99e203e3ab77acc5b65c6ba))

## 0.1.0 (2026-10-19)


### Features

* scaffold reelbarrow ([a39258c](https://github.com/DArtagan/reelbarrow/commit/a39258c3bcdd81a59ec570c6bbb52e2e5cb0fd13))


### Documentation

* record what the first push verified ([6b57fd6](https://github.com/DArtagan/reelbarrow/commit/6b57fd67b09912c94fb51ca50121f2dec36a9ba8))
