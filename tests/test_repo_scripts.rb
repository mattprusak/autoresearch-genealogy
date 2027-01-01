#!/usr/bin/env ruby
# frozen_string_literal: true

# Which files the two repository checks look at. Run: ruby tests/test_repo_scripts.rb
# Every case runs the real script in a temporary copy, with an invented term.

require "fileutils"
require "minitest/autorun"
require "open3"
require "tmpdir"

# Test names and output hold accents, also where the system says ASCII.
Encoding.default_external = Encoding::UTF_8

class RepoScriptsTest < Minitest::Test
  ROOT = File.expand_path("..", __dir__)
  TERM = "Zzyzxfamily"
  # A Git hook sets GIT_DIR. It must not leak into the temporary repositories.
  GIT_ENV = ENV.keys.grep(/\AGIT_/).to_h { |key| [key, nil] }.freeze

  def git(dir, *args)
    out, status = Open3.capture2e(GIT_ENV, "git", "-C", dir, "-c", "user.name=t", "-c", "user.email=t@example.com",
                                  "-c", "commit.gpgsign=false", "-c", "core.hooksPath=/dev/null", *args)
    assert status.success?, "git #{args.join(' ')}: #{out}"
    out.strip
  end

  def write(dir, path, text)
    full = File.join(dir, path)
    FileUtils.mkdir_p(File.dirname(full))
    File.write(full, text, mode: "a")
  end

  def shortcut(dir, path, target)
    File.symlink(target, File.join(dir, path))
    git(dir, "add", path)
  rescue NotImplementedError, Errno::EACCES
    skip "This system has no shortcuts."
  end

  # --- privacy-audit-repo -------------------------------------------------

  # A repository whose term was added and removed on a side line of history.
  # The block decides which ref keeps that line reachable.
  def audit_passes?(*flags)
    Dir.mktmpdir("copy [1] ") do |dir|
      FileUtils.mkdir_p(File.join(dir, "scripts"))
      FileUtils.cp(File.join(ROOT, "scripts/privacy-audit-repo"), File.join(dir, "scripts"))
      write(dir, ".private/anonymization-denylist.txt", "#{TERM}\n")
      write(dir, ".gitignore", ".private/\n")
      git(dir, "init", "-q", "-b", "main")
      git(dir, "add", ".")
      git(dir, "commit", "-qm", "start")
      git(dir, "checkout", "-q", "-b", "side")
      File.write(File.join(dir, "note.txt"), "#{TERM}\n")
      git(dir, "add", ".")
      git(dir, "commit", "-qm", "add")
      File.write(File.join(dir, "note.txt"), "clean\n")
      git(dir, "commit", "-qam", "remove")
      side = git(dir, "rev-parse", "side")
      git(dir, "checkout", "-q", "main")
      git(dir, "branch", "-qD", "side")
      yield dir, side
      env = GIT_ENV.merge("PRIVACY_AUDIT_REPORT_DIR" => File.join(dir, ".private/reports"))
      @output, status = Open3.capture2e(env, "ruby", File.join(dir, "scripts/privacy-audit-repo"), *flags)
      status.success?
    end
  end

  SKIP = %w[--skip-remote upstream].freeze

  def test_audit_skips_a_remote_only_when_asked
    fork = lambda do |dir, side|
      git(dir, "remote", "add", "upstream", "https://example.com/original.git")
      git(dir, "update-ref", "refs/remotes/upstream/main", side)
    end
    refute(audit_passes?(&fork))
    assert_includes @output, "--skip-remote upstream"
    assert(audit_passes?(*SKIP, &fork))
    assert_includes @output, "not scanned: fetched branches of upstream"
  end

  def test_audit_scans_every_other_ref
    refs = %w[refs/heads/work refs/tags/v1 refs/remotes/origin/main refs/remotes/upstream-copy/main]
    refs.each do |ref|
      refute(audit_passes?(*SKIP) do |dir, side|
        git(dir, "remote", "add", "upstream", "https://example.com/original.git")
        git(dir, "update-ref", ref, side)
      end, ref)
      assert_includes @output, "finding group"
    end
  end

  def test_audit_refuses_flags_it_does_not_know
    [%w[--skip-remote], %w[--skip-remote *], %w[--skip-remote --all], %w[--all upstream]].each do |flags|
      refute(audit_passes?(*flags) { nil }, flags.join(" "))
      assert_includes @output, "Usage:"
    end
  end

  def test_audit_skips_only_the_branches_of_one_known_remote
    url = "https://example.com/original.git"
    { [] => "no remote called upstream", %w[upstream/own] => "no remote called upstream",
      %w[upstream upstream/own] => "cannot be told apart" }.each do |names, message|
      refute(audit_passes?(*SKIP) do |dir, side|
        # Git itself no longer adds two remotes that share a place, but old settings can hold them.
        names.each do |name|
          git(dir, "config", "remote.#{name}.url", url)
          git(dir, "config", "remote.#{name}.fetch", "+refs/heads/*:refs/remotes/#{name}/*")
        end
        git(dir, "update-ref", "refs/remotes/upstream/own/main", side)
      end, names.join(" "))
      assert_includes @output, message
    end
    refute(audit_passes?(*SKIP) do |dir, side|
      git(dir, "remote", "add", "upstream", url)
      git(dir, "remote", "add", "mine", url)
      git(dir, "config", "--add", "remote.mine.fetch", "+refs/heads/*:refs/remotes/upstream/mine/*")
      git(dir, "update-ref", "refs/remotes/upstream/mine/main", side)
    end)
    assert_includes @output, "cannot be told apart"
  end

  def test_audit_refuses_when_another_remote_can_write_into_the_skipped_one
    %w[+refs/heads/*:refs/remotes/* +refs/*:refs/* refs/heads/*:remotes/upstream/* +refs/heads/*:refs/remotes/Upstream/*].each do |fetch|
      refute(audit_passes?(*SKIP) do |dir, side|
        git(dir, "remote", "add", "upstream", "https://example.com/original.git")
        git(dir, "config", "remote.mine.url", "https://example.com/mine.git")
        git(dir, "config", "remote.mine.fetch", fetch)
        git(dir, "update-ref", "refs/remotes/upstream/topic", side)
      end, fetch)
      assert_includes @output, "cannot be told apart"
    end
    assert(audit_passes?(*SKIP) do |dir, _|
      git(dir, "remote", "add", "upstream", "https://example.com/original.git")
      git(dir, "remote", "add", "mine", "https://example.com/mine.git")
      git(dir, "config", "--add", "remote.mine.fetch", "+refs/tags/*:refs/tags/*")
    end, @output)
  end

  def test_audit_refuses_when_git_reads_a_remote_it_does_not_list
    %w[remotes/other remotes/.other branches/other].each do |file|
      refute(audit_passes?(*SKIP) do |dir, side|
        git(dir, "remote", "add", "upstream", "https://example.com/original.git")
        write(dir, ".git/#{file}", "URL: ../other\nPull: +refs/heads/*:refs/remotes/upstream/*\n")
        git(dir, "update-ref", "refs/remotes/upstream/topic", side)
      end, file)
      assert_includes @output, "cannot be told apart"
    end
  end

  def test_audit_reads_where_a_shortcut_leads_and_not_the_file_there
    assert(audit_passes? { |dir, _| shortcut(dir, "terms.txt", ".private/anonymization-denylist.txt") }, @output)
    refute(audit_passes? { |dir, _| shortcut(dir, "gone.txt", "../#{TERM}/note.md") })
    assert_includes @output, "1 finding group"
  end

  # Somebody's own settings must not decide what is found.
  def test_audit_scans_what_was_typed_in_during_a_merge
    [%w[log.diffMerges separate], %w[log.diffMerges off], %w[log.diffMerges combined], ["diff.count.textconv", "wc -l"]].each do |setting|
      refute(audit_passes? do |dir, _|
        git(dir, "checkout", "-q", "-b", "other")
        git(dir, "commit", "-q", "--allow-empty", "-m", "other")
        git(dir, "checkout", "-q", "main")
        git(dir, "merge", "-q", "--no-ff", "--no-commit", "other")
        write(dir, "typed.txt", "#{TERM}\n")
        git(dir, "add", ".")
        git(dir, "commit", "-qm", "merge")
        git(dir, "checkout", "-q", "other")
        git(dir, "config", *setting)
        write(dir, ".git/info/attributes", "*.txt diff=count\n")
      end, setting.join(" "))
      assert_includes @output, "finding group"
    end
  end

  # The merge leaves no trace of the term in the files, so a plain `git log` skips that line.
  def test_audit_scans_a_merged_line_that_undid_its_changes
    refute(audit_passes?(*SKIP) do |dir, side|
      git(dir, "remote", "add", "upstream", "https://example.com/original.git")
      git(dir, "checkout", "-q", "--detach", side)
      git(dir, "rm", "-q", "note.txt")
      git(dir, "commit", "-qm", "undo")
      undone = git(dir, "rev-parse", "HEAD")
      git(dir, "checkout", "-q", "main")
      write(dir, "other.txt", "other\n")
      git(dir, "add", ".")
      git(dir, "commit", "-qm", "other")
      git(dir, "merge", "-q", "--no-edit", undone)
      git(dir, "update-ref", "refs/remotes/upstream/main", undone)
    end)
    assert_includes @output, "finding group"
  end

  def test_audit_reads_files_with_accents_in_their_names
    refute(audit_passes? do |dir, _side|
      write(dir, "Café.md", "#{TERM}\n")
      git(dir, "add", ".")
    end)
    assert_includes @output, "finding group"
  end

  def test_audit_refuses_a_clone_without_the_whole_history
    refute(audit_passes? do |dir, _side|
      File.write(File.join(dir, ".git/shallow"), "#{git(dir, 'rev-parse', 'HEAD')}\n")
    end)
    assert_includes @output, "part of the history"
  end

  def test_audit_scans_upstream_commits_once_merged
    refute(audit_passes?(*SKIP) do |dir, side|
      git(dir, "remote", "add", "upstream", "https://example.com/original.git")
      git(dir, "update-ref", "refs/remotes/upstream/main", side)
      git(dir, "merge", "-q", "--no-edit", side)
    end)
  end

  # --- validate-repo ------------------------------------------------------

  # `inside` unpacks the files in a folder of somebody else's repository.
  def validate(with_git: true, inside: false, env: {})
    Dir.mktmpdir("copy [1] ") do |top|
      dir = inside ? File.join(top, "unpacked") : top
      if inside
        write(top, ".gitignore", "/unpacked/reference/new.md\n")
        git(top, "init", "-q")
      end
      files, = Open3.capture2(GIT_ENV, "git", "-C", ROOT, "ls-files", "-z", "--cached", "--others", "--exclude-standard")
      files.force_encoding("UTF-8").split("\0").each do |path|
        next unless File.file?(File.join(ROOT, path))

        FileUtils.mkdir_p(File.dirname(File.join(dir, path)))
        FileUtils.cp(File.join(ROOT, path), File.join(dir, path))
      end
      if with_git
        git(dir, "init", "-q")
        git(dir, "add", ".")
      end
      yield dir if block_given?
      Open3.capture2e(GIT_ENV.merge(env), RbConfig.ruby, File.join(dir, "scripts/validate-repo")).first
    end
  end

  def test_validator_passes_on_the_repository
    assert_includes validate, "validate-repo: ok"
  end

  def test_validator_ignores_a_private_folder
    out = validate { |dir| write(dir, "Genealogy/Research_Log.md", "See [old note](gone.md).\n") }
    assert_includes out, "validate-repo: ok"
  end

  def test_validator_reports_a_link_to_an_ignored_file
    out = validate do |dir|
      write(dir, "Genealogy/Private.md", "private\n")
      write(dir, "reference/glossary.md", "\n[note](../Genealogy/Private.md)\n")
    end
    assert_includes out, "reference/glossary.md: broken markdown link ../Genealogy/Private.md"
  end

  def test_validator_does_not_follow_a_shortcut_to_a_private_file
    number = %w[000 00 0000].join("-")
    out = validate do |dir|
      write(dir, "Genealogy/Private.md", "[x](gone.md) #{number}\n")
      shortcut(dir, "reference/shortcut.md", "../Genealogy/Private.md")
    end
    assert_includes out, "validate-repo: ok"
    out = validate { |dir| shortcut(dir, "shortcut.md", "../#{number}/note.md") }
    assert_includes out, "shortcut.md: contains US Social Security number pattern"
  end

  def test_validator_counts_a_shortcut_to_a_file_of_the_repository
    out = validate do |dir|
      git(dir, "mv", "reference/glossary.md", "glossary.md")
      shortcut(dir, "reference/glossary.md", "../glossary.md")
    end
    assert_includes out, "validate-repo: ok"
  end

  def test_validator_still_checks_a_new_file_before_it_is_added
    out = validate { |dir| write(dir, "reference/new.md", "[x](gone.md)\n") }
    assert_includes out, "reference/new.md: broken markdown link gone.md"
  end

  def test_validator_works_without_git
    assert_includes validate(with_git: false), "validate-repo: ok"
    Dir.mktmpdir do |bin|
      # Ruby on a Mac asks uname which system it runs on.
      uname = `which uname`.strip
      FileUtils.ln_s(uname, bin) unless uname.empty?
      assert_includes validate(with_git: false, env: { "PATH" => bin }), "validate-repo: ok"
    end
  end

  def test_validator_checks_a_zip_unpacked_inside_another_repository
    out = validate(with_git: false, inside: true) { |dir| write(dir, "reference/new.md", "[x](gone.md)\n") }
    assert_includes out, "reference/new.md: broken markdown link gone.md"
  end

  def test_validator_reads_files_with_capitals_in_the_ending
    out = validate { |dir| write(dir, "reference/NEW.MD", "[x](gone.md)\n") }
    assert_includes out, "reference/NEW.MD: broken markdown link gone.md"
  end

  # macOS keeps both spellings of an accent on disk, and Git reports the short one.
  def test_validator_reads_files_with_accents_in_their_names
    ["Samplé.md", "Sample\u0301.md"].each do |name|
      out = validate do |dir|
        write(dir, "reference/#{name}", "[x](gone.md) #{%w[123 45 6789].join('-')}\n")
        git(dir, "add", ".")
      end
      assert_match(/reference\/Sampl.+: broken markdown link gone.md/, out)
      assert_match(/reference\/Sampl.+: contains US Social Security number pattern/, out)
    end
  end

  # --- validate-genealogy-vault.rb ----------------------------------------

  VAULT_CORE_FILES = %w[
    _Index.md Family_Tree.md Research_Log.md Open_Questions.md Data_Inventory.md
    Timeline.md Genetic_Profile.md Chromosome_Painting.md Witness_Network.md
    Unresolved_Persons.md Research_Strategy.md
  ].freeze
  VAULT_TOOLKIT_FILES = %w[
    _Toolkit/autoresearch-genealogy/START_HERE.md
    _Toolkit/autoresearch-genealogy/guides/privacy-mode.md
    _Toolkit/autoresearch-genealogy/guides/prompt-picker.md
    _Toolkit/autoresearch-genealogy/guides/no-obsidian-setup.md
    _Toolkit/autoresearch-genealogy/checklists/share-safely.md
    _Toolkit/autoresearch-genealogy/review-cards/01-tree-expansion.md
    _Toolkit/autoresearch-genealogy/review-cards/12-dna-chromosome-analysis.md
  ].freeze

  def write_bin(dir, path, text)
    full = File.join(dir, path)
    FileUtils.mkdir_p(File.dirname(full))
    File.binwrite(full, text)
  end

  def run_vault_validator(backslashes: false, ruby_flags: [])
    Dir.mktmpdir("vault ") do |dir|
      (VAULT_CORE_FILES + VAULT_TOOLKIT_FILES).each { |path| write_bin(dir, path, "# Placeholder\n") }
      yield dir if block_given?
      # Only Windows treats backslash as a path separator; POSIX treats it as a literal character.
      vault_env = backslashes && File::ALT_SEPARATOR ? dir.tr("/", File::ALT_SEPARATOR) : dir
      script = File.join(ROOT, "scripts/validate-genealogy-vault.rb")
      Open3.capture2e(GIT_ENV.merge("GENEALOGY_VAULT" => vault_env), RbConfig.ruby, *ruby_flags, script)
    end
  end

  def test_vault_validator_scans_crlf_and_backslash_paths
    out, status = run_vault_validator(backslashes: true) do |dir|
      write_bin(dir, "People/Living_Sample.md",
                "---\r\ntype: person\r\nlife_status: living\r\nborn: 1990-05-12\r\n---\r\nИмя: Тест\r\n")
    end
    refute status.success?, "expected validator to fail on CRLF living person"
    assert_includes out, "People/Living_Sample.md: person file missing evidence_tier"
    assert_includes out, "People/Living_Sample.md: person file missing profile_status"
    assert_includes out, "People/Living_Sample.md: living person must not expose exact born date"
    refute_includes out, "\\People/"
  end

  def test_vault_validator_handles_utf8_bom_crlf_and_ascii_default_encoding
    out, status = run_vault_validator(backslashes: true, ruby_flags: %w[-EUS-ASCII]) do |dir|
      write_bin(dir, "People/Deceased_Sample.md",
                "\uFEFF---\r\ntype: person\r\nname: \"Пример Предок\"\r\nlife_status: deceased\r\n" \
                "evidence_tier: speculative\r\nprofile_status: stub\r\n---\r\nЗаметка с кириллицей.\r\n")
    end
    assert status.success?, out
    assert_includes out, "validate-genealogy-vault: ok"
  end

  def test_vault_validator_flags_crlf_confidence_and_body_date_for_living_person
    out, status = run_vault_validator(backslashes: true) do |dir|
      write_bin(dir, "People/Unknown_Sample.md",
                "---\r\ntype: person\r\nlife_status: unknown\r\nevidence_tier: speculative\r\n" \
                "profile_status: stub\r\nconfidence: low\r\n---\r\nRecorded on 14 May 1988.\r\n")
    end
    refute status.success?
    assert_includes out, "People/Unknown_Sample.md: old confidence frontmatter remains"
    assert_includes out, "People/Unknown_Sample.md: unknown person body contains exact date-like private detail"
  end

  def test_vault_validator_reports_invalid_utf8_without_crashing
    out, status = run_vault_validator(backslashes: true) do |dir|
      body = "---\ntype: person\nlife_status: deceased\nevidence_tier: speculative\n" \
             "profile_status: stub\n---\n".b + "\xC8\xEC\xFF".b + "\n".b
      write_bin(dir, "People/Legacy_CP1251.md", body)
    end
    refute status.success?
    assert_includes out, "People/Legacy_CP1251.md: not valid UTF-8; re-save the note as UTF-8"
    refute_includes out, "Traceback"
    refute_includes out, "ArgumentError"
  end

  def test_vault_validator_reports_non_ascii_path_with_forward_slashes
    out, status = run_vault_validator(backslashes: true) do |dir|
      write_bin(dir, "People/Иван_Пример.md",
                "---\r\ntype: person\r\nlife_status: living\r\nborn: 1991-03-04\r\n---\r\nЗаметка\r\n")
    end
    refute status.success?
    assert_includes out, "People/Иван_Пример.md: person file missing evidence_tier"
    assert_includes out, "People/Иван_Пример.md: person file missing profile_status"
    assert_includes out, "People/Иван_Пример.md: living person must not expose exact born date"
    refute_includes out, "People\\Иван_Пример.md"
  end
end
