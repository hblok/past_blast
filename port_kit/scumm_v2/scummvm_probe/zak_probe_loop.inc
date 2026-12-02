	// Included from the pinned ScummEngine::go after the boot script.
	if (_game.id == GID_ZAK && _game.version == 2 && std::getenv("ZAK_SCUMMVM_PROBE")) {
		unsigned audioRemainder = 0;
		auto dump = [&]() {
			std::printf("ZAK state {\"room\":%d,\"resource\":%d,\"userPut\":%d,\"seed\":%u,"
			            "\"override\":%d,\"busy\":%d,\"vars\":[",
			            _currentRoom, _roomResource, _userPut, _rnd.getSeed(),
			            vm.cutScenePtr[vm.cutSceneStackPointer] != 0, isScriptRunning(2));
			for (int i = 0; i < 256; ++i)
				std::printf("%s%u", i ? "," : "", unsigned(uint16(_scummVars[i])));
			std::printf("],\"objects\":[");
			for (int i = 0; i < _numGlobalObjects; ++i)
				std::printf("%s%d", i ? "," : "", (getState(i) << 4) | getOwner(i));
			std::printf("],\"actors\":[");
			for (int i = 0; i < _numActors; ++i) {
				const Actor *actor = _actors[i];
				auto position = actor->getRealPos();
				const int moving = actor->_moving;
				// Put the reference's movement flags in the port's order.
				const int flags = (moving & MF_NEW_LEG) | ((moving & MF_LAST_LEG) >> 2) |
				                  ((moving & (MF_IN_LEG | MF_TURN)) << 1) | (moving & MF_FROZEN);
				std::printf("%s[%d,%d,%d,%d,%d,%d]", i ? "," : "", actor->getRoom(), position.x,
				            position.y, actor->getFacing(), flags, actor->_costume);
			}
			std::puts("]}");
			std::fflush(stdout);
		};

		std::puts("ZAK ready");
		std::fflush(stdout);
		char line[1024];
		while (!shouldQuit() && std::fgets(line, sizeof(line), stdin)) {
			int a, b, c, d;
			unsigned seed;
			char code[512];
			if (std::sscanf(line, "step %d", &a) == 1 && a >= 0 && a <= 20000) {
				for (int i = 0; i < a && !shouldQuit(); ++i) {
					const int jiffies = MAX(1, int(VAR(VAR_TIMER_NEXT)));
					const unsigned samples = audioRemainder + _mixer->getOutputRate() * MIN(jiffies, 15);
					audioRemainder = samples % 60;
					Common::Array<byte> audio;
					audio.resize(samples / 60 * 4); // Stereo signed 16-bit PCM, discarded.
					static_cast<Audio::MixerImpl *>(_mixer)->mixCallback(audio.data(), audio.size());
					scummLoop(jiffies);
				}
			} else if (std::sscanf(line, "sentence %d %d %d", &a, &b, &c) == 3) {
				doSentence(a, b, c);
			} else if (std::sscanf(line, "actor %d %d %d %d", &a, &b, &c, &d) == 4 && a > 0 && a < _numActors) {
				_actors[a]->putActor(c, d, b);
			} else if (std::sscanf(line, "room %d", &a) == 1 && a >= 0 && a <= 255) {
				startScene(a, nullptr, 0);
			} else if (std::sscanf(line, "var %d %d", &a, &b) == 2 && a >= 0 && a < _numVariables) {
				writeVar(a, b);
			} else if (std::sscanf(line, "seed %u", &seed) == 1) {
				_rnd.setSeed(seed);
				audioRemainder = 0;
			} else if (!std::strcmp(line, "escape\n")) {
				abortCutscene();
			} else if (!std::strcmp(line, "save\n")) {
				Common::String name;
				_saveLoadDescription = "Zak comparison baseline";
				if (!saveState(99, false, name))
					error("Cannot save the comparison baseline");
			} else if (!std::strcmp(line, "load\n")) {
				if (!loadState(99, false))
					error("Cannot load the comparison baseline");
			} else if (std::sscanf(line, "probe %510[0-9a-f]", code) == 1 && !(std::strlen(code) % 2)) {
				// The last directory slot has no script in the DOS V2 game.
				const int id = _numScripts - 1;
				stopScript(id);
				_res->nukeResource(rtScript, id);
				const unsigned size = std::strlen(code) / 2;
				byte *data = _res->createResource(rtScript, id, _resourceHeaderSize + size);
				memset(data, 0, _resourceHeaderSize);
				for (unsigned i = 0; i < size; ++i) {
					unsigned value;
					std::sscanf(code + 2 * i, "%2x", &value);
					data[_resourceHeaderSize + i] = byte(value);
				}
				runScript(id, false, false, nullptr);
			} else if (!std::strcmp(line, "quit\n")) {
				break;
			} else if (std::strcmp(line, "state\n")) {
				error("Unknown Zak probe command: %s", line);
			}
			dump();
		}
		return Common::kNoError;
	}
