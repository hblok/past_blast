engines/scumm/scumm.o: zak_scumm.cpp $(ZAK_PROBE_DIR)/zak_probe_loop.inc
	$(QUIET_CXX)$(CXX) $(CXXFLAGS) $(CPPFLAGS) -I"$(ZAK_PROBE_DIR)" -c "$<" -o "$@"

engines/scumm/actor.o: zak_actor.cpp $(ZAK_PROBE_DIR)/zak_probe_speech.inc
	$(QUIET_CXX)$(CXX) $(CXXFLAGS) $(CPPFLAGS) -I"$(ZAK_PROBE_DIR)" -c "$<" -o "$@"
