	// Included from the pinned ScummEngine::actorTalk after speaker validation.
	if (_game.id == GID_ZAK && _game.version == 2 && std::getenv("ZAK_SCUMMVM_PROBE")) {
		std::printf("ZAK speech %d ", getTalkingActor());
		for (const byte *ch = _charsetBuffer; *ch; ++ch)
			std::printf("%02x", *ch);
		std::puts("");
	}
