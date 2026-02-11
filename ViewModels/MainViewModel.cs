using DetektorZwierzat.Core;
using DetektorZwierzat.Models;
using DetektorZwierzat.Services;
using System.Collections.ObjectModel;

namespace DetektorZwierzat.ViewModels
{
    public class MainViewModel : ViewModelBase
    {
    private readonly VideoService _videoService;
    private string _videoFolderPath = @"C:\Videos"; // Default path - can be changed
    private VideoInfo? _selectedVideo;
    private string? _currentVideoSource;

    public ObservableCollection<VideoInfo> Videos { get; } = new ObservableCollection<VideoInfo>();

    public RelayCommand LoadVideosCommand { get; }
    public RelayCommand PlayVideoCommand { get; }
    public RelayCommand ToggleDarkModeCommand { get; }
    public RelayCommand SelectFolderCommand { get; }

    private bool _isDarkMode = true;
    public bool IsDarkMode
    {
        get => _isDarkMode;
        set => SetProperty(ref _isDarkMode, value);
    }

    public string VideoFolderPath
    {
        get => _videoFolderPath;
        set => SetProperty(ref _videoFolderPath, value);
    }

    public VideoInfo? SelectedVideo
    {
        get => _selectedVideo;
        set
        {
            if (SetProperty(ref _selectedVideo, value) && value != null)
            {
                CurrentVideoSource = value.FilePath;
            }
        }
    }

    public string? CurrentVideoSource
    {
        get => _currentVideoSource;
        set => SetProperty(ref _currentVideoSource, value);
    }

    public MainViewModel()
    {
        _videoService = new VideoService();
        LoadVideosCommand = new RelayCommand(OnLoadVideos);
        PlayVideoCommand = new RelayCommand(OnPlayVideo, CanPlayVideo);
        ToggleDarkModeCommand = new RelayCommand(OnToggleDarkMode);
        SelectFolderCommand = new RelayCommand(OnSelectFolder);
        
        // Load videos on startup
        LoadVideos();
    }

    private void OnLoadVideos(object? parameter)
    {
        LoadVideos();
    }

    private bool CanPlayVideo(object? parameter)
    {
        return SelectedVideo != null && System.IO.File.Exists(SelectedVideo.FilePath);
    }

    private void OnPlayVideo(object? parameter)
    {
        if (SelectedVideo == null) return;

        try
        {
            var startInfo = new System.Diagnostics.ProcessStartInfo
            {
                FileName = SelectedVideo.FilePath,
                UseShellExecute = true
            };
            System.Diagnostics.Process.Start(startInfo);
        }
        catch (System.Exception)
        {
            // Handle error - could show message to user
        }
    }

    private void OnToggleDarkMode(object? parameter)
    {
        IsDarkMode = !IsDarkMode;
        var theme = IsDarkMode ? "Dark" : "Light";
        var uri = new System.Uri($"Themes/{theme}.xaml", System.UriKind.Relative);
        
        var appResources = System.Windows.Application.Current.Resources;
        appResources.MergedDictionaries.Clear();
        appResources.MergedDictionaries.Add(new System.Windows.ResourceDictionary { Source = uri });
    }

    private void OnSelectFolder(object? parameter)
    {
        var dialog = new Microsoft.Win32.OpenFolderDialog
        {
            InitialDirectory = VideoFolderPath,
            Title = "Wybierz folder z filmami"
        };

        if (dialog.ShowDialog() == true)
        {
            VideoFolderPath = dialog.FolderName;
            LoadVideos();
        }
    }

    private void LoadVideos()
    {
        Videos.Clear();
        var videos = _videoService.GetVideosFromFolder(VideoFolderPath);
        foreach (var video in videos)
        {
            Videos.Add(video);
        }
    }
    }
}
