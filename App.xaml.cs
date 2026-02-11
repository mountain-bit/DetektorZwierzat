using System.Configuration;
using System.Data;
using System.Windows;
using DetektorZwierzat.Views;
using DetektorZwierzat.ViewModels;

namespace DetektorZwierzat
{
    /// <summary>
    /// Interaction logic for App.xaml
    /// </summary>
    public partial class App : Application
    {
        protected override void OnStartup(StartupEventArgs e)
        {
            base.OnStartup(e);
            var mainWindow = new MainWindow();
            var mainViewModel = new MainViewModel();
            mainWindow.DataContext = mainViewModel;
            mainWindow.Show();
        }
    }
}
